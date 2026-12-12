import os
from datetime import timedelta

import psycopg
from dotenv import load_dotenv
from flask import Flask, render_template, request
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from .db import close_db, neon_host

csrf = CSRFProtect()


def create_app(test_config=None):
    production = os.getenv('FITNESS_PRODUCTION') == '1'
    if not production:
        load_dotenv()
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv('SECRET_KEY'),
        DATABASE_URL=os.getenv('DATABASE_URL'),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.getenv('SESSION_COOKIE_SECURE', 'false').lower() == 'true',
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    for key in ('PUBLIC_ORIGIN', 'MAIL_PROVIDER', 'MAIL_FROM', 'RESEND_API_KEY',
                'APPS_SCRIPT_URL', 'MAIL_SIGNING_SECRET'):
        app.config[key] = os.getenv(key, '')
    if test_config:
        app.config.update(test_config)
    if not app.config['SECRET_KEY'] or len(app.config['SECRET_KEY']) < 32:
        raise RuntimeError('Configurează SECRET_KEY cu minimum 32 de caractere.')
    if not app.config['DATABASE_URL']:
        raise RuntimeError('Configurează DATABASE_URL.')
    if production:
        neon_host(app.config['DATABASE_URL'])
        app.config.update(DEBUG=False, SESSION_COOKIE_SECURE=True, NEON_TLS=True)
        # Render termină TLS la proxy. Flask-WTF folosește schema HTTPS pentru CSRF.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
    csrf.init_app(app)
    app.teardown_appcontext(close_db)
    from . import auth, views, commands, accounts, subscriptions, staff, activities, finance
    app.register_blueprint(auth.bp)
    app.register_blueprint(views.bp)
    app.register_blueprint(accounts.bp)
    app.register_blueprint(subscriptions.bp)
    app.register_blueprint(staff.bp)
    app.register_blueprint(activities.bp)
    app.register_blueprint(finance.bp)
    commands.register(app)

    @app.after_request
    def security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Cache-Control'] = 'no-store'
        if production and request.is_secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        return response

    @app.errorhandler(psycopg.Error)
    def database_error(error):
        # Nu înregistrăm mesajul SQL: poate conține date personale.
        app.logger.error('Eroare PostgreSQL: %s', type(error).__name__)
        if request.path.startswith('/api/v1/'):
            from .responses import json_result
            return json_result(status=503, messages=[{'category': 'danger', 'text': 'Baza de date nu este disponibilă. Verifică dacă PostgreSQL este pornit.'}])
        return render_template('error.html', message='Baza de date nu este disponibilă. Verifică configurația sau contactează administratorul.'), 503

    for code, message in [(400, 'Cerere invalidă sau formular expirat. Reîncarcă pagina.'),
                          (403, 'Nu ai permisiunea de a accesa această pagină.'),
                          (404, 'Pagina sau înregistrarea nu există.')]:
        app.register_error_handler(code, lambda error, message=message: (render_template('error.html', message=message), error.code))
    from . import api
    from . import extensions_api
    app.register_blueprint(extensions_api.bp)
    api.register(app)
    return app
