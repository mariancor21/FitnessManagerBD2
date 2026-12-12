from functools import wraps

from flask import Blueprint, abort, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .auth_limits import limit_ip, admit
from .db import get_db
from .responses import render_template

bp = Blueprint('auth', __name__)
ROLES = {'ADMIN', 'ANTRENOR', 'MEMBRU'}
DUMMY_HASH = generate_password_hash('unusable-dummy-value')
USER_QUERY = '''SELECT u.*, r.denumire AS rol FROM public.utilizatori u
                JOIN public.roluri r ON r.id_rol = u.id_rol'''


def valid_profile(user):
    return (user['rol'] == 'ADMIN' and user['id_membru'] is None and user['id_antrenor'] is None
            or user['rol'] == 'MEMBRU' and user['id_membru'] is not None and user['id_antrenor'] is None
            or user['rol'] == 'ANTRENOR' and user['id_antrenor'] is not None and user['id_membru'] is None)


@bp.before_app_request
def load_user():
    g.user = None
    if session.get('user_id'):
        user = get_db().execute(USER_QUERY + ' WHERE u.id_utilizator = %s AND u.activ = true',
                                (session['user_id'],)).fetchone()
        if (user and user['rol'] in ROLES and valid_profile(user)
                and session.get('version', 0) == user.get('versiune_sesiune', 0)):
            g.user = user
        else:
            session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for('auth.login'))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    return roles_required('ADMIN')(view)


def roles_required(*roles):
    """Permisiunile provin numai din utilizatorul încărcat din PostgreSQL."""
    def decorate(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user['rol'] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorate


@bp.route('/autentificare', methods=['GET', 'POST'])
def login():
    if g.user:
        return redirect(url_for('main.dashboard'))
    if request.method == 'POST':
        limit_ip('login-ip', 60)
        username = request.form.get('username', '').strip()
        if len(username) > 100 or not admit('login-identitate', username.lower(), 15, 600):
            abort(429)
        password = request.form.get('password', '')
        user = get_db().execute(USER_QUERY + ''' WHERE lower(u.username)=lower(%s) OR lower(u.email)=lower(%s)
            ORDER BY (u.username=%s) DESC, (lower(u.username)=lower(%s)) DESC LIMIT 1''', (username,) * 4).fetchone()
        stored = user['parola_hash'] if user else ''
        supported = stored.startswith(('scrypt:', 'pbkdf2:'))
        try:
            matches = check_password_hash(stored if supported else DUMMY_HASH, password)
        except (ValueError, TypeError):
            matches = False
        if matches and supported and user and user['activ'] and user['rol'] in ROLES and valid_profile(user):
            session.clear()
            session['user_id'] = user['id_utilizator']
            session['version'] = user.get('versiune_sesiune', 0)
            session.permanent = True
            return redirect(url_for('main.dashboard'))
        flash('Nume de utilizator sau parolă incorectă ori cont indisponibil.', 'danger')
    # Doar prezentare: preferința nu devine niciodată rol de sesiune.
    preference = request.values.get('profil', '')
    if preference not in ROLES:
        preference = ''
    return render_template('login.html', preference=preference,
                           show_form=bool(preference) or request.method == 'POST')


@bp.post('/deconectare')
@login_required
def logout():
    session.clear()
    return redirect(url_for('auth.login'))
