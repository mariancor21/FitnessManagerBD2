"""Clase, rezervări și programări. Toate filtrele de proprietar sunt aplicate în SQL."""
from datetime import date, datetime, timedelta
from calendar import Calendar

from flask import Blueprint, abort, flash, g, redirect, request, url_for
from psycopg.errors import ForeignKeyViolation

from .auth import admin_required, login_required, roles_required
from .db import get_db
from .responses import render_template

bp = Blueprint('activities', __name__)


@bp.get('/calendar')
@login_required
def calendar_view():
    today = date.today()
    try:
        month = date.fromisoformat(request.args.get('luna', today.replace(day=1).isoformat())).replace(day=1)
        if not 1900 <= month.year <= 2100:
            raise ValueError
        selected = date.fromisoformat(request.args.get('zi', today.isoformat() if month == today.replace(day=1) else month.isoformat()))
        if selected.replace(day=1) != month:
            raise ValueError
    except ValueError:
        abort(400)
    weeks = Calendar(firstweekday=0).monthdatescalendar(month.year, month.month)
    start, end = weeks[0][0], weeks[-1][-1] + timedelta(days=1)
    db = get_db()
    role = g.user['rol']
    query = '''SELECT c.id_clasa,c.denumire,c.data_ora_start,c.durata_minute,c.capacitate,
        (SELECT count(*) FROM public.rezervari_clase r WHERE r.id_clasa=c.id_clasa
         AND r.status='CONFIRMATA') AS inscrisi
        FROM public.clase_fitness c WHERE c.data_ora_start>=%s AND c.data_ora_start<%s'''
    params = (start, end)
    if role == 'MEMBRU':
        query = query.replace('SELECT c.id_clasa', '''SELECT EXISTS (
            SELECT 1 FROM public.rezervari_clase mine WHERE mine.id_clasa=c.id_clasa
            AND mine.id_membru=%s AND mine.status='CONFIRMATA') AS rezervata,c.id_clasa''', 1)
        params = (g.user['id_membru'], start, end)
    if role == 'ANTRENOR':
        query += ' AND c.id_antrenor=%s'
        params += (g.user['id_antrenor'],)
    classes = db.execute(query + ' ORDER BY c.data_ora_start,c.id_clasa', params).fetchall()
    query = '''SELECT p.id_programare,p.data_ora_start,p.durata_minute
        FROM public.programari_personale p WHERE p.status='PROGRAMATA'
        AND p.data_ora_start>=%s AND p.data_ora_start<%s'''
    params = (start, end)
    if role in {'MEMBRU', 'ANTRENOR'}:
        column = 'id_membru' if role == 'MEMBRU' else 'id_antrenor'
        query += f' AND p.{column}=%s'
        params += (g.user[column],)
    appointments = db.execute(query + ' ORDER BY p.data_ora_start,p.id_programare', params).fetchall()
    events = {day: [] for week in weeks for day in week}
    for kind, rows in [('class', classes), ('appointment', appointments)]:
        for row in rows:
            day = row['data_ora_start'].date()
            if day in events:
                events[day].append(dict(row, kind=kind))
    for rows in events.values():
        rows.sort(key=lambda row: row['data_ora_start'])
    month_names = ('Ianuarie', 'Februarie', 'Martie', 'Aprilie', 'Mai', 'Iunie',
                   'Iulie', 'August', 'Septembrie', 'Octombrie', 'Noiembrie', 'Decembrie')
    return render_template('calendar.html', weeks=weeks, events=events, selected=selected,
        month=month, today=today, month_label=f'{month_names[month.month-1]} {month.year}',
        previous=(month-timedelta(days=1)).replace(day=1),
        following=(month+timedelta(days=32)).replace(day=1))


def positive_id(value):
    number = int(value)
    if not 1 <= number <= 2147483647:
        raise ValueError('Identificator invalid.')
    return number


def event_values(form):
    try:
        start = datetime.fromisoformat(form.get('data_ora_start', ''))
        duration = int(form.get('durata_minute', ''))
        if start.tzinfo is not None or start <= datetime.now() or not 1 <= duration <= 480:
            raise ValueError
        end = start + timedelta(minutes=duration)
    except (ValueError, OverflowError):
        raise ValueError('Alege un moment viitor și o durată între 1 și 480 de minute.') from None
    return start, duration, end


def trainer_available(db, trainer_id, start, end, *, class_id=0, appointment_id=0):
    # Apelantul blochează antrenorul înainte de verificare și păstrează blocarea până la commit.
    conflict = db.execute('''SELECT 1 FROM public.clase_fitness WHERE id_antrenor=%s AND id_clasa<>%s
        AND data_ora_start<%s AND data_ora_start+durata_minute*interval '1 minute'>%s
        UNION ALL SELECT 1 FROM public.programari_personale WHERE id_antrenor=%s
        AND id_programare<>%s AND status='PROGRAMATA' AND data_ora_start<%s
        AND data_ora_start+durata_minute*interval '1 minute'>%s LIMIT 1''',
        (trainer_id, class_id, end, start, trainer_id, appointment_id, end, start)).fetchone()
    if conflict:
        raise ValueError('Antrenorul are deja o clasă sau o programare în acest interval.')


def member_available(db, member_id, start, end, *, class_id=0):
    conflict = db.execute('''SELECT 1 FROM public.programari_personale WHERE id_membru=%s
        AND status='PROGRAMATA' AND data_ora_start<%s
        AND data_ora_start+durata_minute*interval '1 minute'>%s
        UNION ALL SELECT 1 FROM public.rezervari_clase r JOIN public.clase_fitness c ON c.id_clasa=r.id_clasa
        WHERE r.id_membru=%s AND r.status='CONFIRMATA' AND c.id_clasa<>%s AND c.data_ora_start<%s
        AND c.data_ora_start+c.durata_minute*interval '1 minute'>%s
        UNION ALL SELECT 1 FROM public.inghetari f JOIN public.abonamente a USING(id_abonament)
        WHERE a.id_membru=%s AND f.inceput<%s AND f.sfarsit>%s LIMIT 1''',
        (member_id, end, start, member_id, class_id, end, start, member_id, end, start)).fetchone()
    if conflict:
        raise ValueError('Interval indisponibil: membrul are o activitate sau un abonament înghețat.')


@bp.get('/clase')
@login_required
def classes():
    db = get_db()
    query = '''SELECT c.*, a.nume AS antrenor_nume,a.prenume AS antrenor_prenume,
        (SELECT count(*) FROM public.rezervari_clase r WHERE r.id_clasa=c.id_clasa AND r.status='CONFIRMATA') AS inscrisi
        FROM public.clase_fitness c JOIN public.antrenori a ON a.id_antrenor=c.id_antrenor'''
    if g.user['rol'] == 'ANTRENOR':
        rows = db.execute(query + ' WHERE c.id_antrenor=%s ORDER BY c.data_ora_start DESC LIMIT 200', (g.user['id_antrenor'],)).fetchall()
    elif g.user['rol'] == 'MEMBRU':
        rows = db.execute(query + ' WHERE c.data_ora_start>CURRENT_TIMESTAMP ORDER BY c.data_ora_start LIMIT 200').fetchall()
    else:
        rows = db.execute(query + ' ORDER BY c.data_ora_start DESC LIMIT 200').fetchall()
    reservations = []
    if g.user['rol'] == 'MEMBRU':
        reservations = db.execute('''SELECT r.id_rezervare,r.id_clasa,r.status,c.denumire,c.data_ora_start,
            c.data_ora_start>CURRENT_TIMESTAMP AS viitoare FROM public.rezervari_clase r
            JOIN public.clase_fitness c ON c.id_clasa=r.id_clasa
            WHERE r.id_membru=%s ORDER BY c.data_ora_start DESC LIMIT 200''', (g.user['id_membru'],)).fetchall()
    return render_template('classes.html', classes=rows, reservations=reservations)


@bp.route('/clase/nou', methods=['GET', 'POST'])
@bp.route('/clase/<int:class_id>/editare', methods=['GET', 'POST'])
@admin_required
def class_form(class_id=None):
    db = get_db()
    values = {}
    if class_id is not None:
        values = db.execute('SELECT * FROM public.clase_fitness WHERE id_clasa=%s', (class_id,)).fetchone()
        if values is None:
            abort(404)
    original_trainer = values.get('id_antrenor')
    if request.method == 'POST':
        values = {k: request.form.get(k, '').strip() for k in
                  ('denumire', 'id_antrenor', 'data_ora_start', 'durata_minute', 'capacitate', 'descriere')}
        try:
            start, duration, end = event_values(request.form)
            trainer_id = original_trainer if class_id else positive_id(values['id_antrenor'])
            capacity = int(values['capacitate'])
            if not values['denumire'] or len(values['denumire']) > 100 or not 1 <= capacity <= 10000:
                raise ValueError('Denumirea acceptă 1–100 caractere; capacitatea trebuie să fie între 1 și 10000.')
            with db.transaction():
                if db.execute('SELECT id_antrenor FROM public.antrenori WHERE id_antrenor=%s FOR UPDATE', (trainer_id,)).fetchone() is None:
                    raise ValueError('Antrenorul nu mai există.')
                if class_id:
                    current = db.execute('SELECT * FROM public.clase_fitness WHERE id_clasa=%s FOR UPDATE', (class_id,)).fetchone()
                    if current is None:
                        abort(404)
                    booked = db.execute("SELECT count(*) AS n FROM public.rezervari_clase WHERE id_clasa=%s AND status<>'ANULATA'", (class_id,)).fetchone()['n']
                    if booked and (start != current['data_ora_start'] or duration != current['durata_minute']):
                        raise ValueError('O clasă cu rezervări nu poate fi reprogramată. Creează o clasă separată.')
                    if capacity < booked:
                        raise ValueError('Capacitatea nu poate fi mai mică decât numărul rezervărilor existente.')
                trainer_available(db, trainer_id, start, end, class_id=class_id or 0)
                params = (values['denumire'], trainer_id, start, duration, capacity, values['descriere'] or None)
                if class_id:
                    db.execute('''UPDATE public.clase_fitness SET denumire=%s,id_antrenor=%s,data_ora_start=%s,
                        durata_minute=%s,capacitate=%s,descriere=%s WHERE id_clasa=%s''', params + (class_id,))
                else:
                    db.execute('''INSERT INTO public.clase_fitness
                        (denumire,id_antrenor,data_ora_start,durata_minute,capacitate,descriere) VALUES (%s,%s,%s,%s,%s,%s)''', params)
            db.commit()
            flash('Clasa a fost salvată.', 'success')
            return redirect(url_for('activities.classes'))
        except ValueError as error:
            db.rollback()
            flash(str(error), 'warning')
    trainers = db.execute('SELECT id_antrenor,nume,prenume FROM public.antrenori ORDER BY nume,prenume').fetchall()
    return render_template('class_form.html', values=values, class_id=class_id,
                           original_trainer=original_trainer, trainers=trainers)


@bp.route('/clase/<int:class_id>/stergere', methods=['GET', 'POST'])
@admin_required
def class_delete(class_id):
    db = get_db()
    item = db.execute('SELECT id_clasa,denumire FROM public.clase_fitness WHERE id_clasa=%s', (class_id,)).fetchone()
    if item is None:
        abort(404)
    if request.method == 'POST':
        try:
            with db.transaction():
                db.execute('DELETE FROM public.clase_fitness WHERE id_clasa=%s', (class_id,))
            db.commit()
            flash('Clasa a fost ștearsă.', 'success')
        except ForeignKeyViolation:
            db.rollback()
            flash('Clasa are rezervări și nu poate fi ștearsă.', 'warning')
        return redirect(url_for('activities.classes'))
    return render_template('confirm.html', heading='Ștergi clasa?', detail=item['denumire'], back=url_for('activities.classes'))


@bp.get('/clase/<int:class_id>/participanti')
@roles_required('ADMIN', 'ANTRENOR')
def participants(class_id):
    db = get_db()
    query = 'SELECT id_clasa,denumire FROM public.clase_fitness WHERE id_clasa=%s'
    params = (class_id,)
    if g.user['rol'] == 'ANTRENOR':
        query += ' AND id_antrenor=%s'
        params += (g.user['id_antrenor'],)
    item = db.execute(query, params).fetchone()
    if item is None:
        abort(404)
    # Nu sunt expuse date de contact, plăți sau profiluri complete.
    query = '''SELECT m.nume,m.prenume,r.status FROM public.rezervari_clase r
        JOIN public.membri m ON m.id_membru=r.id_membru
        JOIN public.clase_fitness c ON c.id_clasa=r.id_clasa WHERE r.id_clasa=%s
        AND r.status<>'ANULATA' '''
    params = (class_id,)
    if g.user['rol'] == 'ANTRENOR':
        query += ' AND c.id_antrenor=%s'
        params += (g.user['id_antrenor'],)
    rows = db.execute(query + ' ORDER BY m.nume,m.prenume', params).fetchall()
    return render_template('participants.html', item=item, participants=rows)


@bp.post('/clase/<int:class_id>/rezervare')
@roles_required('MEMBRU')
def reserve(class_id):
    db = get_db()
    member_id = g.user['id_membru']
    try:
        with db.transaction():
            db.execute('SELECT id_membru FROM public.membri WHERE id_membru=%s FOR UPDATE', (member_id,))
            item = db.execute('SELECT * FROM public.clase_fitness WHERE id_clasa=%s FOR UPDATE', (class_id,)).fetchone()
            if item is None:
                abort(404)
            if item['data_ora_start'] <= datetime.now():
                raise ValueError('Clasa a început deja.')
            booked = db.execute("SELECT count(*) AS n FROM public.rezervari_clase WHERE id_clasa=%s AND status='CONFIRMATA'", (class_id,)).fetchone()['n']
            existing = db.execute('SELECT id_rezervare,status FROM public.rezervari_clase WHERE id_clasa=%s AND id_membru=%s', (class_id, member_id)).fetchone()
            if existing and existing['status'] != 'ANULATA':
                raise ValueError('Ai deja o rezervare la această clasă.')
            if booked >= item['capacitate']:
                raise ValueError('Clasa este completă. Alege alt interval.')
            member_available(db, member_id, item['data_ora_start'],
                             item['data_ora_start'] + timedelta(minutes=item['durata_minute']), class_id=class_id)
            db.execute('''INSERT INTO public.rezervari_clase (id_membru,id_clasa,status) VALUES (%s,%s,'CONFIRMATA')
                ON CONFLICT (id_membru,id_clasa) DO UPDATE SET status='CONFIRMATA',data_rezervare=CURRENT_TIMESTAMP''', (member_id, class_id))
        db.commit()
        flash('Rezervarea a fost confirmată.', 'success')
    except ValueError as error:
        db.rollback()
        flash(str(error), 'warning')
    return redirect(url_for('activities.classes'))


@bp.post('/rezervari/<int:reservation_id>/anulare')
@roles_required('MEMBRU')
def cancel_reservation(reservation_id):
    db = get_db()
    with db.transaction():
        # Aceeași ordine a blocărilor ca la rezervare: membru, apoi clasă.
        db.execute('SELECT id_membru FROM public.membri WHERE id_membru=%s FOR UPDATE', (g.user['id_membru'],))
        item = db.execute('''SELECT c.id_clasa,c.data_ora_start,r.status FROM public.rezervari_clase r
            JOIN public.clase_fitness c ON c.id_clasa=r.id_clasa
            WHERE r.id_rezervare=%s AND r.id_membru=%s FOR UPDATE OF c,r''', (reservation_id, g.user['id_membru'])).fetchone()
        if item is None:
            abort(404)
        if item['status'] != 'CONFIRMATA' or item['data_ora_start'] <= datetime.now():
            flash('Doar rezervările confirmate pentru clase viitoare pot fi anulate.', 'warning')
        else:
            db.execute("UPDATE public.rezervari_clase SET status='ANULATA' WHERE id_rezervare=%s AND id_membru=%s", (reservation_id, g.user['id_membru']))
            flash('Rezervarea a fost anulată.', 'success')
    db.commit()
    return redirect(url_for('activities.classes'))


@bp.get('/programari')
@login_required
def appointments():
    query = '''SELECT p.*,m.nume AS membru_nume,m.prenume AS membru_prenume,
        a.nume AS antrenor_nume,a.prenume AS antrenor_prenume,
        p.data_ora_start>CURRENT_TIMESTAMP AS viitoare
        FROM public.programari_personale p JOIN public.membri m ON m.id_membru=p.id_membru
        JOIN public.antrenori a ON a.id_antrenor=p.id_antrenor'''
    params = ()
    if g.user['rol'] == 'ANTRENOR':
        query += ' WHERE p.id_antrenor=%s'
        params = (g.user['id_antrenor'],)
    elif g.user['rol'] == 'MEMBRU':
        query += ' WHERE p.id_membru=%s'
        params = (g.user['id_membru'],)
    rows = get_db().execute(query + ' ORDER BY p.data_ora_start DESC LIMIT 200', params).fetchall()
    return render_template('appointments.html', appointments=rows)


@bp.route('/programari/nou', methods=['GET', 'POST'])
@roles_required('ADMIN', 'MEMBRU', 'ANTRENOR')
def appointment_form():
    db = get_db()
    values = {}
    if request.method == 'GET' and request.args.get('zi'):
        try:
            chosen_day = date.fromisoformat(request.args['zi'])
            values = {'data_ora_start': chosen_day.isoformat() + 'T09:00', 'durata_minute': 60}
        except ValueError:
            abort(400)
    if request.method == 'POST':
        values = {k: request.form.get(k, '').strip() for k in
                  ('id_membru', 'id_antrenor', 'data_ora_start', 'durata_minute', 'observatii')}
        try:
            start, duration, end = event_values(request.form)
            member_id = g.user['id_membru'] if g.user['rol'] == 'MEMBRU' else positive_id(values['id_membru'])
            trainer_id = g.user['id_antrenor'] if g.user['rol'] == 'ANTRENOR' else positive_id(values['id_antrenor'])
            with db.transaction():
                if db.execute('SELECT id_membru FROM public.membri WHERE id_membru=%s FOR UPDATE', (member_id,)).fetchone() is None:
                    raise ValueError('Membrul nu mai există.')
                if db.execute('SELECT id_antrenor FROM public.antrenori WHERE id_antrenor=%s FOR UPDATE', (trainer_id,)).fetchone() is None:
                    raise ValueError('Antrenorul nu mai există.')
                trainer_available(db, trainer_id, start, end)
                member_available(db, member_id, start, end)
                db.execute('''INSERT INTO public.programari_personale
                    (id_membru,id_antrenor,data_ora_start,durata_minute,status,observatii)
                    VALUES (%s,%s,%s,%s,'PROGRAMATA',%s)''', (member_id, trainer_id, start, duration, values['observatii'] or None))
            db.commit()
            flash('Programarea a fost creată.', 'success')
            return redirect(url_for('activities.appointments'))
        except ValueError as error:
            db.rollback()
            flash(str(error), 'warning')
    if g.user['rol'] == 'ANTRENOR':
        trainers = db.execute('SELECT id_antrenor,nume,prenume FROM public.antrenori WHERE id_antrenor=%s', (g.user['id_antrenor'],)).fetchall()
        values['id_antrenor'] = g.user['id_antrenor']
    else:
        trainers = db.execute('SELECT id_antrenor,nume,prenume FROM public.antrenori ORDER BY nume,prenume').fetchall()
    members = db.execute('SELECT id_membru,nume,prenume FROM public.membri ORDER BY nume,prenume').fetchall() if g.user['rol'] in {'ADMIN', 'ANTRENOR'} else []
    return render_template('appointment_form.html', values=values, trainers=trainers, members=members)


@bp.post('/programari/<int:appointment_id>/status')
@login_required
def appointment_status(appointment_id):
    db = get_db()
    role = g.user['rol']
    status = request.form.get('status')
    allowed = {'ANULATA'} if role == 'MEMBRU' else {'ANULATA', 'FINALIZATA'}
    if status not in allowed:
        abort(400)
    query = 'SELECT * FROM public.programari_personale WHERE id_programare=%s'
    params = (appointment_id,)
    if role == 'ANTRENOR':
        query += ' AND id_antrenor=%s'
        params += (g.user['id_antrenor'],)
    elif role == 'MEMBRU':
        query += ' AND id_membru=%s'
        params += (g.user['id_membru'],)
    with db.transaction():
        item = db.execute(query + ' FOR UPDATE', params).fetchone()
        if item is None:
            abort(404)
        now = datetime.now()
        if item['status'] != 'PROGRAMATA':
            flash('Programarea a fost deja încheiată sau anulată.', 'warning')
        elif role == 'MEMBRU' and item['data_ora_start'] <= now:
            flash('Nu poți anula o programare care a început deja.', 'warning')
        elif status == 'FINALIZATA' and item['data_ora_start'] + timedelta(minutes=item['durata_minute']) > now:
            flash('Programarea poate fi finalizată numai după încheierea intervalului.', 'warning')
        else:
            # Refolosim filtrul proprietarului și la UPDATE.
            where = query.split(' WHERE ', 1)[1]
            db.execute('UPDATE public.programari_personale SET status=%s WHERE ' + where, (status,) + params)
            flash('Statusul programării a fost actualizat.', 'success')
    db.commit()
    return redirect(url_for('activities.appointments'))


@bp.get('/programul-meu')
@roles_required('ANTRENOR')
def schedule():
    rows = get_db().execute('''SELECT 'Clasă' AS tip,denumire AS titlu,data_ora_start,durata_minute
        FROM public.clase_fitness WHERE id_antrenor=%s AND data_ora_start>=CURRENT_DATE
        UNION ALL SELECT 'Programare', 'Antrenament personal',data_ora_start,durata_minute
        FROM public.programari_personale WHERE id_antrenor=%s AND status='PROGRAMATA'
        AND data_ora_start>=CURRENT_DATE ORDER BY data_ora_start LIMIT 200''',
        (g.user['id_antrenor'],) * 2).fetchall()
    return render_template('schedule.html', events=rows)
