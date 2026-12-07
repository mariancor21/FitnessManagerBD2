"""Administrarea conturilor și înscrierea publică a membrilor."""
from flask import Blueprint, abort, flash, g, redirect, request, url_for
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from werkzeug.security import generate_password_hash

from .auth import admin_required, valid_profile
from .db import get_db
from .responses import json_result, render_template

bp = Blueprint('accounts', __name__)

# Fragmente SQL fixe: numele tabelelor nu provin din formulare.
PROFILE_SQL = {
    'MEMBRU': {
        'available': '''SELECT m.id_membru AS id, m.nume, m.prenume, m.email
            FROM public.membri m WHERE NOT EXISTS
            (SELECT 1 FROM public.utilizatori u WHERE u.id_membru=m.id_membru)
            ORDER BY m.nume, m.prenume, m.id_membru''',
        'lock': 'SELECT id_membru AS id FROM public.membri WHERE id_membru=%s FOR UPDATE',
        'linked': 'SELECT id_utilizator FROM public.utilizatori WHERE id_membru=%s',
        'insert': '''INSERT INTO public.membri (nume, prenume, email, telefon)
            VALUES (%s,%s,%s,%s) RETURNING id_membru AS id''',
    },
    'ANTRENOR': {
        'available': '''SELECT a.id_antrenor AS id, a.nume, a.prenume, a.email
            FROM public.antrenori a WHERE NOT EXISTS
            (SELECT 1 FROM public.utilizatori u WHERE u.id_antrenor=a.id_antrenor)
            ORDER BY a.nume, a.prenume, a.id_antrenor''',
        'lock': 'SELECT id_antrenor AS id FROM public.antrenori WHERE id_antrenor=%s FOR UPDATE',
        'linked': 'SELECT id_utilizator FROM public.utilizatori WHERE id_antrenor=%s',
        'insert': '''INSERT INTO public.antrenori (nume, prenume, email, telefon)
            VALUES (%s,%s,%s,%s) RETURNING id_antrenor AS id''',
    },
}


def account_values(form):
    values = {key: form.get(key, '').strip() for key in
              ('username', 'email', 'profile_id', 'nume', 'prenume', 'telefon')}
    errors = []
    if not values['username'] or len(values['username']) > 50:
        errors.append('Numele de utilizator este obligatoriu și acceptă maximum 50 de caractere.')
    email = values['email']
    if len(email) > 100 or email.count('@') != 1 or not all(email.split('@')) or any(c.isspace() for c in email):
        errors.append('Introdu o adresă de email validă de maximum 100 de caractere.')
    password = form.get('password', '')
    if len(password) < 12 or len(password) > 256:
        errors.append('Parola trebuie să aibă între 12 și 256 de caractere.')
    if password != form.get('password_confirm', ''):
        errors.append('Parolele introduse nu coincid.')
    if values['profile_id']:
        try:
            values['profile_id'] = int(values['profile_id'])
            if not 1 <= values['profile_id'] <= 2147483647:
                raise ValueError
        except ValueError:
            errors.append('Profilul selectat este invalid.')
    else:
        values['profile_id'] = None
        for key in ('nume', 'prenume'):
            if not values[key] or len(values[key]) > 50:
                errors.append(f'Câmpul {key} este obligatoriu pentru un profil nou (maximum 50 de caractere).')
        if len(values['telefon']) > 20:
            errors.append('Telefonul acceptă maximum 20 de caractere.')
    return values, errors


def insert_account(db, values, password_hash, profile_id, role, *, active):
    db.execute('INSERT INTO public.roluri (denumire) VALUES (%s) ON CONFLICT (denumire) DO NOTHING', (role,))
    db.execute('''INSERT INTO public.utilizatori
        (username,email,parola_hash,id_rol,id_membru,id_antrenor,activ)
        SELECT %s,%s,%s,id_rol,%s,%s,%s FROM public.roluri WHERE denumire=%s''',
        (values['username'], values['email'], password_hash,
         profile_id if role == 'MEMBRU' else None,
         profile_id if role == 'ANTRENOR' else None, active, role))


def register_account(role):
    if g.user is not None:
        abort(403)
    form = {key: request.form.get(key, '') for key in
            ('username', 'email', 'nume', 'prenume', 'password', 'password_confirm')}
    values, errors = account_values(form)
    if not errors:
        values['email'] = values['email'].lower()
        password_hash = generate_password_hash(form['password'], method='scrypt')
        db = get_db()
        try:
            with db.transaction():
                if db.execute('''SELECT 1 FROM public.membri WHERE lower(email)=%s
                    UNION ALL SELECT 1 FROM public.antrenori WHERE lower(email)=%s
                    UNION ALL SELECT 1 FROM public.utilizatori WHERE lower(email)=%s LIMIT 1''',
                              (values['email'],) * 3).fetchone() is not None:
                    raise ValueError
                profile = db.execute(PROFILE_SQL[role]['insert'],
                    (values['nume'], values['prenume'], values['email'], None)).fetchone()
                insert_account(db, values, password_hash, profile['id'], role, active=False)
            db.commit()
            return json_result(status=201, messages=[{'category': 'success',
                'text': 'Cererea a fost trimisă. Te poți conecta după ce administratorul activează contul.'}])
        except (UniqueViolation, ValueError):
            db.rollback()
            errors.append('Nu am putut crea contul cu aceste date. Verifică username-ul sau contactează sala dacă ai deja un profil.')
    return json_result(status=422, messages=[{'category': 'danger', 'text': error} for error in errors])


@bp.get('/conturi')
@admin_required
def index():
    role = request.args.get('rol', '')
    status = request.args.get('stare', '')
    query = request.args.get('q', '').strip()
    page = request.args.get('pagina', 1, type=int)
    if role not in {'', 'ADMIN', 'MEMBRU', 'ANTRENOR'} or status not in {'', 'activ', 'inactiv'}:
        abort(400)
    if len(query) > 100 or not 1 <= page <= 100_000_000:
        abort(400)
    conditions = []
    params = []
    if role:
        conditions.append('r.denumire=%s')
        params.append(role)
    if status:
        conditions.append('u.activ=%s')
        params.append(status == 'activ')
    if query:
        conditions.append('''(strpos(lower(u.username), lower(%s)) > 0
            OR strpos(lower(u.email), lower(%s)) > 0)''')
        params.extend((query, query))
    where = ' WHERE ' + ' AND '.join(conditions) if conditions else ''
    page_size = 20 if request.blueprint == 'api' else 100
    rows = get_db().execute('''SELECT u.id_utilizator, u.username, u.email, u.activ, r.denumire AS rol,
        m.nume AS membru_nume, m.prenume AS membru_prenume,
        a.nume AS antrenor_nume, a.prenume AS antrenor_prenume
        FROM public.utilizatori u JOIN public.roluri r ON r.id_rol=u.id_rol
        LEFT JOIN public.membri m ON m.id_membru=u.id_membru
        LEFT JOIN public.antrenori a ON a.id_antrenor=u.id_antrenor'''
        + where + ' ORDER BY u.id_utilizator DESC LIMIT %s OFFSET %s',
        (*params, page_size + 1, (page - 1) * page_size)).fetchall()
    return render_template('accounts.html', accounts=rows[:page_size],
                           page=page, has_next=len(rows) > page_size)


@bp.route('/conturi/nou/<role>', methods=['GET', 'POST'])
@admin_required
def create(role):
    if role not in PROFILE_SQL:
        abort(404)
    db = get_db()
    sql = PROFILE_SQL[role]
    values = {}
    if request.method == 'POST':
        values, errors = account_values(request.form)
        if not errors:
            try:
                # Profilul și contul se salvează împreună sau se anulează împreună.
                with db.transaction():
                    profile_id = values['profile_id']
                    if profile_id is not None:
                        if db.execute(sql['lock'], (profile_id,)).fetchone() is None:
                            raise ValueError('Profilul selectat nu mai există.')
                        if db.execute(sql['linked'], (profile_id,)).fetchone() is not None:
                            raise ValueError('Profilul are deja un cont, posibil inactiv. Alege alt profil sau creează unul nou.')
                    else:
                        profile_id = db.execute(sql['insert'], (values['nume'], values['prenume'],
                            values['email'], values['telefon'] or None)).fetchone()['id']
                    insert_account(db, values, generate_password_hash(request.form['password'], method='scrypt'),
                                   profile_id, role, active=True)
                db.commit()
                flash(f'Contul {values["username"]} a fost creat cu rolul {role}. Se poate autentifica acum.', 'success')
                return redirect(url_for('accounts.index'))
            except (UniqueViolation, ForeignKeyViolation):
                db.rollback()
                errors.append('Username-ul, emailul sau profilul este deja utilizat ori profilul nu mai există. Nu a fost creat niciun cont sau profil nou.')
            except ValueError as error:
                db.rollback()
                errors.append(str(error))
        for error in errors:
            flash(error, 'danger')
    profiles = db.execute(sql['available']).fetchall()
    # Parolele nu sunt incluse în context și nu se repopulează la eroare.
    return render_template('account_form.html', role=role, values=values, profiles=profiles)


@bp.route('/conturi/<int:user_id>/editare', methods=['GET', 'POST'])
@admin_required
def edit(user_id):
    db = get_db()
    account = db.execute('''SELECT u.id_utilizator,u.username,u.email,u.activ,u.id_membru,u.id_antrenor,
        r.denumire AS rol FROM public.utilizatori u JOIN public.roluri r ON r.id_rol=u.id_rol
        WHERE u.id_utilizator=%s''', (user_id,)).fetchone()
    if account is None:
        abort(404)
    if account['rol'] not in PROFILE_SQL or not valid_profile(account):
        abort(403)
    values = dict(account)
    if request.method == 'POST':
        values.update(username=request.form.get('username', '').strip(),
                      email=request.form.get('email', '').strip(), activ=request.form.get('activ') == 'da')
        email = values['email']
        if not values['username'] or len(values['username']) > 50 or len(email) > 100 or email.count('@') != 1 or not all(email.split('@')) or any(c.isspace() for c in email):
            flash('Introdu un username și un email valide.', 'danger')
        else:
            try:
                with db.transaction():
                    db.execute('''UPDATE public.utilizatori SET username=%s,email=%s,activ=%s
                        WHERE id_utilizator=%s''', (values['username'], email, values['activ'], user_id))
                db.commit()
                flash('Contul a fost actualizat. Dezactivarea blochează și sesiunile existente la următoarea cerere.', 'success')
                return redirect(url_for('accounts.index'))
            except UniqueViolation:
                db.rollback()
                flash('Username-ul sau emailul este deja folosit.', 'danger')
    return render_template('account_edit.html', values=values)


@admin_required
def activate(user_id):
    db = get_db()
    with db.transaction():
        account = db.execute('''UPDATE public.utilizatori u SET activ=true
            FROM public.roluri r WHERE u.id_utilizator=%s AND r.id_rol=u.id_rol
              AND ((r.denumire='MEMBRU' AND u.id_membru IS NOT NULL AND u.id_antrenor IS NULL)
                OR (r.denumire='ANTRENOR' AND u.id_antrenor IS NOT NULL AND u.id_membru IS NULL))
            RETURNING u.id_utilizator''', (user_id,)).fetchone()
        if account is None:
            abort(404)
    db.commit()
    return json_result(messages=[{'category': 'success',
        'text': 'Contul a fost activat. Utilizatorul se poate conecta acum.'}])
