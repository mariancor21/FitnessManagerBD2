from datetime import date

from flask import Blueprint, abort, flash, g, redirect, request, url_for
from psycopg.errors import ForeignKeyViolation, UniqueViolation

from .auth import admin_required, login_required
from .db import get_db
from .responses import render_template

bp = Blueprint('main', __name__)


@bp.get('/')
@login_required
def dashboard():
    db = get_db()
    role = g.user['rol']
    if role == 'ADMIN':
        stats = db.execute('''SELECT
            (SELECT count(*) FROM public.membri) AS membri,
            (SELECT count(*) FROM public.antrenori) AS antrenori,
            (SELECT count(*) FROM public.abonamente WHERE status='ACTIV'
             AND data_start<=CURRENT_DATE AND CURRENT_DATE<data_sfarsit) AS abonamente,
            (SELECT count(*) FROM public.clase_fitness WHERE data_ora_start >= CURRENT_TIMESTAMP) AS clase''').fetchone()
        recent = db.execute('SELECT * FROM public.membri ORDER BY data_inscriere DESC, id_membru DESC LIMIT 5').fetchall()
    elif role == 'MEMBRU':
        stats = db.execute('''SELECT
            (SELECT count(*) FROM public.abonamente WHERE id_membru=%s AND status='ACTIV'
             AND data_start<=CURRENT_DATE AND CURRENT_DATE<data_sfarsit) AS abonamente,
            (SELECT count(*) FROM public.rezervari_clase WHERE id_membru=%s AND status='CONFIRMATA') AS rezervari,
            (SELECT count(*) FROM public.programari_personale WHERE id_membru=%s
             AND status='PROGRAMATA' AND data_ora_start>=CURRENT_TIMESTAMP) AS programari''',
            (g.user['id_membru'],) * 3).fetchone()
        recent = []
    else:
        stats = db.execute('''SELECT
            (SELECT count(*) FROM public.clase_fitness WHERE id_antrenor=%s AND data_ora_start>=CURRENT_TIMESTAMP) AS clase,
            (SELECT count(*) FROM public.programari_personale WHERE id_antrenor=%s
             AND status='PROGRAMATA' AND data_ora_start>=CURRENT_TIMESTAMP) AS programari''',
            (g.user['id_antrenor'],) * 2).fetchone()
        recent = []
    active, upcoming = [], []
    if role == 'MEMBRU':
        active = db.execute('''SELECT t.denumire,a.data_start,a.data_sfarsit FROM public.abonamente a
            JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip WHERE a.id_membru=%s AND a.status='ACTIV'
            AND a.data_start<=CURRENT_DATE AND a.data_sfarsit>CURRENT_DATE ORDER BY a.data_sfarsit''', (g.user['id_membru'],)).fetchall()
        upcoming = db.execute('''SELECT data_ora_start,durata_minute FROM public.programari_personale
            WHERE id_membru=%s AND status='PROGRAMATA' AND data_ora_start>CURRENT_TIMESTAMP
            ORDER BY data_ora_start LIMIT 5''', (g.user['id_membru'],)).fetchall()
    elif role == 'ANTRENOR':
        upcoming = db.execute('''SELECT denumire,data_ora_start,durata_minute FROM public.clase_fitness
            WHERE id_antrenor=%s AND data_ora_start>CURRENT_TIMESTAMP ORDER BY data_ora_start LIMIT 5''', (g.user['id_antrenor'],)).fetchall()
    template = {'ADMIN': 'dashboards/admin.html', 'ANTRENOR': 'dashboards/trainer.html', 'MEMBRU': 'dashboards/member.html'}[role]
    expiring = []
    if role in {'ADMIN', 'MEMBRU'}:
        query = '''SELECT a.id_abonament,t.denumire,a.data_sfarsit,
            a.data_sfarsit-CURRENT_DATE AS zile_ramase,m.nume,m.prenume
            FROM public.abonamente a
            JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip
            JOIN public.membri m ON m.id_membru=a.id_membru
            WHERE a.status='ACTIV' AND a.data_start<=CURRENT_DATE
            AND a.data_sfarsit>CURRENT_DATE AND a.data_sfarsit<=CURRENT_DATE+7'''
        params = ()
        if role == 'MEMBRU':
            query += ' AND a.id_membru=%s'
            params = (g.user['id_membru'],)
        expiring = db.execute(query + ' ORDER BY a.data_sfarsit,a.id_abonament LIMIT 10', params).fetchall()
    return render_template(template, stats=stats, recent=recent, active=active, upcoming=upcoming,
                           expiring=expiring)


@bp.get('/membri')
@admin_required
def members():
    search = request.args.get('q', '').strip()[:100]
    page = max(1, request.args.get('pagina', 1, type=int))
    # Căutare literală: caracterele LIKE nu devin wildcard-uri introduse de utilizator.
    pattern = '%' + search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    where = 'WHERE nume ILIKE %s OR prenume ILIKE %s OR email ILIKE %s'
    db = get_db()
    total = db.execute('SELECT count(*) AS n FROM public.membri ' + where, (pattern,) * 3).fetchone()['n']
    page = min(page, max(1, (total + 19) // 20))
    rows = db.execute('SELECT * FROM public.membri ' + where + ' ORDER BY id_membru DESC LIMIT 20 OFFSET %s',
                      (pattern,) * 3 + ((page - 1) * 20,)).fetchall()
    return render_template('members.html', members=rows, total=total, page=page, search=search)


def find_member(member_id):
    member = get_db().execute('SELECT * FROM public.membri WHERE id_membru=%s', (member_id,)).fetchone()
    if member is None:
        abort(404)
    return member


def member_values(form):
    values = {key: form.get(key, '').strip() for key in
              ('nume', 'prenume', 'email', 'telefon', 'data_nasterii', 'data_inscriere')}
    errors = []
    for key, limit in [('nume', 50), ('prenume', 50), ('email', 100), ('telefon', 20)]:
        if len(values[key]) > limit or (key != 'telefon' and not values[key]):
            errors.append(f'Câmpul {key} este obligatoriu (cu excepția telefonului) și acceptă maximum {limit} caractere.')
    email = values['email']
    if email.count('@') != 1 or not all(email.split('@')) or any(c.isspace() for c in email):
        errors.append('Introdu o adresă de email validă.')
    for key in ('data_nasterii', 'data_inscriere'):
        if not values[key] and key == 'data_nasterii':
            values[key] = None
            continue
        try:
            parsed = date.fromisoformat(values[key])
            if parsed > date.today():
                raise ValueError
            values[key] = parsed
        except ValueError:
            errors.append(f'Câmpul {key} trebuie să fie o dată validă, cel târziu astăzi.')
    if not errors and values['data_nasterii'] and values['data_nasterii'] > values['data_inscriere']:
        errors.append('Data nașterii trebuie să fie anterioară sau egală cu data înscrierii.')
    values['telefon'] = values['telefon'] or None
    return values, errors


@bp.route('/membri/nou', methods=['GET', 'POST'])
@bp.route('/membri/<int:member_id>/editare', methods=['GET', 'POST'])
@admin_required
def member_form(member_id=None):
    member = find_member(member_id) if member_id is not None else {'data_inscriere': date.today()}
    if request.method == 'POST':
        member, errors = member_values(request.form)
        if not errors:
            try:
                with get_db().transaction():
                    params = tuple(member[k] for k in ('nume', 'prenume', 'email', 'telefon', 'data_nasterii', 'data_inscriere'))
                    if member_id is None:
                        get_db().execute('''INSERT INTO public.membri
                            (nume, prenume, email, telefon, data_nasterii, data_inscriere)
                            VALUES (%s,%s,%s,%s,%s,%s)''', params)
                    else:
                        get_db().execute('''UPDATE public.membri SET nume=%s, prenume=%s, email=%s,
                            telefon=%s, data_nasterii=%s, data_inscriere=%s WHERE id_membru=%s''', params + (member_id,))
                get_db().commit()
                flash('Membrul a fost salvat.', 'success')
                return redirect(url_for('main.members'))
            except UniqueViolation:
                get_db().rollback()
                errors.append('Există deja un membru cu această adresă de email.')
        for error in errors:
            flash(error, 'danger')
    return render_template('member_form.html', member=member, member_id=member_id)


@bp.route('/membri/<int:member_id>/stergere', methods=['GET', 'POST'])
@admin_required
def member_delete(member_id):
    member = find_member(member_id)
    if request.method == 'POST':
        try:
            with get_db().transaction():
                get_db().execute('DELETE FROM public.membri WHERE id_membru=%s', (member_id,))
            get_db().commit()
            flash('Membrul a fost șters.', 'success')
        except ForeignKeyViolation:
            get_db().rollback()
            flash('Membrul are abonamente, rezervări, programări sau un cont asociat și nu poate fi șters.', 'warning')
        return redirect(url_for('main.members'))
    return render_template('member_delete.html', member=member)
