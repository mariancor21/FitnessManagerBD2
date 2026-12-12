"""Înscrierea membrilor, confirmarea adresei și recuperarea parolei."""
import hashlib
import re
import secrets

from flask import abort, g, request, session
from psycopg.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from . import mail_delivery
from .accounts import PROFILE_SQL, account_values, insert_account
from .auth import valid_profile
from .auth_limits import admit, limit_ip
from .db import get_db
from .responses import json_result

ACCEPTED = 'Dacă datele permit această operație, vei primi un mesaj. Verifică și folderul Spam.'
INVALID = 'Linkul a expirat sau datele nu sunt valide. Solicită un mesaj nou.'


def message(text, status=200):
    return json_result(status=status, messages=[{'category': 'danger' if status >= 400 else 'success', 'text': text}])


def mail_allowed(email):
    if not mail_delivery.configured():
        abort(503, description='Serviciul de e-mail este momentan indisponibil.')
    limit_ip('solicitare-email', 30)
    # Aceeași limită și același răspuns inclusiv pentru adrese necunoscute.
    return mail_delivery.valid_address(email) and admit('destinatar', email, 5, 3600)


def issue(db, user_id, purpose):
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).digest()
    minutes = 60 if purpose == 'confirmare' else 15
    db.execute('''UPDATE public.utilizatori SET token_hash=%s, token_scop=%s,
        token_expira=clock_timestamp()+make_interval(mins => %s) WHERE id_utilizator=%s''',
        (digest, purpose, minutes, user_id))
    return token


def register_member():
    if g.user:
        abort(403)
    form = {k: request.form.get(k, '') for k in ('username', 'email', 'nume', 'prenume', 'password', 'password_confirm')}
    values, errors = account_values(form)
    email = values['email'] = values['email'].lower()
    allowed = mail_allowed(email)
    if not mail_delivery.valid_address(email):
        errors.append('Introdu o singură adresă de e-mail validă.')
    if '@' in values['username']:
        errors.append('Alege un nume de utilizator fără @.')
    if errors:
        return message(' '.join(errors), 422)
    if not allowed:
        return message(ACCEPTED, 202)
    password_hash = generate_password_hash(form['password'], method='scrypt')
    db = get_db()
    try:
        with db.transaction():
            exists = db.execute('''SELECT 1 FROM public.membri WHERE lower(email)=%s
                UNION ALL SELECT 1 FROM public.antrenori WHERE lower(email)=%s
                UNION ALL SELECT 1 FROM public.utilizatori WHERE lower(email)=%s
                    OR lower(username) IN (lower(%s),%s) LIMIT 1''',
                (email, email, email, values['username'], email)).fetchone()
            if exists:
                return message(ACCEPTED, 202)
            profile = db.execute(PROFILE_SQL['MEMBRU']['insert'],
                                 (values['nume'], values['prenume'], email, None)).fetchone()
            user_id = insert_account(db, values, password_hash, profile['id'], 'MEMBRU', active=False,
                                     pending=True)
            token = issue(db, user_id, 'confirmare')
        db.commit()
    except UniqueViolation:
        db.rollback()
        return message(ACCEPTED, 202)
    mail_delivery.enqueue(email, 'confirmare', token)
    return message(ACCEPTED, 202)


def request_link(purpose):
    email = request.form.get('email', '').strip().lower()
    if not mail_allowed(email):
        return message(ACCEPTED, 202)
    db = get_db()
    with db.transaction():
        user = db.execute('''SELECT u.*, r.denumire AS rol FROM public.utilizatori u
            JOIN public.roluri r ON r.id_rol=u.id_rol WHERE lower(u.email)=%s FOR UPDATE OF u''', (email,)).fetchone()
        if not user or not valid_profile(user):
            return message(ACCEPTED, 202)
        if purpose == 'confirmare':
            eligible = user['email_verificat_la'] is None and (user['activ'] or user['asteapta_email'])
        else:
            eligible = user['activ'] and user['email_verificat_la'] is not None
        if not eligible:
            return message(ACCEPTED, 202)
        token = issue(db, user['id_utilizator'], purpose)
    db.commit()
    mail_delivery.enqueue(email, purpose, token)
    return message(ACCEPTED, 202)


def consume(purpose):
    limit_ip('validare-link', 25)
    token = request.form.get('token', '')
    password = request.form.get('password', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        return message(INVALID, 422)
    if purpose == 'resetare' and (not 12 <= len(password) <= 256 or password != request.form.get('password_confirm')):
        return message('Introdu de două ori aceeași parolă, de 12–256 de caractere.', 422)
    digest = hashlib.sha256(token.encode()).digest()
    db = get_db()
    with db.transaction():
        user = db.execute('''SELECT u.*, r.denumire AS rol FROM public.utilizatori u
            JOIN public.roluri r ON r.id_rol=u.id_rol WHERE token_hash=%s AND token_scop=%s
              AND token_expira > clock_timestamp() FOR UPDATE OF u''', (digest, purpose)).fetchone()
        if not user or not valid_profile(user):
            return message(INVALID, 422)
        if purpose == 'confirmare':
            if (not (user['activ'] or (user['asteapta_email'] and user['rol'] == 'MEMBRU'))
                    or not 1 <= len(password) <= 256 or not check_password_hash(user['parola_hash'], password)):
                return message(INVALID, 422)
            db.execute('''UPDATE public.utilizatori SET activ=true, asteapta_email=false,
                email_verificat_la=clock_timestamp(), token_hash=NULL, token_scop=NULL, token_expira=NULL
                WHERE id_utilizator=%s''', (user['id_utilizator'],))
        else:
            if not user['activ'] or user['email_verificat_la'] is None:
                return message(INVALID, 422)
            db.execute('UPDATE public.utilizatori SET parola_hash=%s WHERE id_utilizator=%s',
                       (generate_password_hash(password, method='scrypt'), user['id_utilizator']))
    db.commit()
    session.clear()
    text = 'Adresa a fost confirmată.' if purpose == 'confirmare' else 'Parola a fost schimbată.'
    return message(text + ' Te poți autentifica.')
