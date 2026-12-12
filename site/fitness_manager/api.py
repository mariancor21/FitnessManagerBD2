"""API cu sesiunea și operațiile aplicației.

Operațiile deja implementate sunt expuse prin adaptoare către aceleași funcții
validate. Formularele API folosesc application/x-www-form-urlencoded și CSRF.
"""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import Blueprint, abort, g, get_flashed_messages, request, send_from_directory
from psycopg.errors import UniqueViolation
from flask_wtf.csrf import CSRFError, generate_csrf

from . import email_accounts, accounts, activities, auth, finance, staff, subscriptions, views, workouts
from .auth import admin_required, login_required, roles_required
from .db import get_db
from .responses import json_result

bp = Blueprint('api', __name__, url_prefix='/api/v1')


def public_user():
    return {key: g.user[key] for key in ('id_utilizator', 'username', 'rol', 'id_membru', 'id_antrenor')} if g.user else None


@bp.get('/session')
def current_session():
    return json_result({'user': public_user(), 'csrf_token': generate_csrf()})


@bp.get('/dashboard')
@login_required
def dashboard():
    response, status = views.dashboard()
    data = response.get_json()['data']
    if g.user['rol'] == 'ADMIN':
        db = get_db()
        data['revenue'] = db.execute("""SELECT coalesce(sum(suma),0) AS total FROM public.plati
            WHERE status_plata='EFECTUATA' AND data_plata>=date_trunc('month',CURRENT_TIMESTAMP)
            AND data_plata<date_trunc('month',CURRENT_TIMESTAMP)+interval '1 month'""").fetchone()
        data.update(report_series(db))
    data['notifications'] = notifications_data()
    return json_result(data, status)


def report_series(db):
    # Serii complete, inclusiv lunile fără înregistrări. Evoluția înseamnă înscrieri,
    # nu prezență la sală sau membri cu abonament activ.
    rows = db.execute("""WITH months AS (
        SELECT generate_series(date_trunc('month',CURRENT_DATE)-interval '11 months',
        date_trunc('month',CURRENT_DATE),interval '1 month') AS month
    ) SELECT to_char(month,'YYYY-MM') AS luna,
        (SELECT coalesce(sum(p.suma),0) FROM public.plati p WHERE p.status_plata='EFECTUATA'
         AND p.data_plata>=month AND p.data_plata<month+interval '1 month') AS incasari,
        (SELECT count(*) FROM public.membri m WHERE m.data_inscriere>=month::date
         AND m.data_inscriere<(month+interval '1 month')::date) AS inscrieri,
        (SELECT count(*) FROM public.membri m
         WHERE m.data_inscriere<(month+interval '1 month')::date) AS membri_total
        FROM months ORDER BY month""").fetchall()
    return {'series': rows}


@bp.get('/rapoarte')
@admin_required
def reports():
    return json_result(report_series(get_db()))


@bp.get('/rapoarte/evolutie.csv')
@admin_required
def members_csv():
    import csv
    from io import StringIO
    from flask import Response
    output = StringIO(newline='')
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Luna', 'Încasări RON', 'Înscrieri', 'Membri total'])
    for row in report_series(get_db())['series']:
        writer.writerow([row[key] for key in ('luna', 'incasari', 'inscrieri', 'membri_total')])
    return Response('\ufeff' + output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment; filename="fitness-manager-evolutie.csv"'})


@bp.get('/membri')
@admin_required
def members():
    search = request.args.get('q', '').strip()[:100]
    selected = request.args.get('status', 'toti')
    if selected not in {'toti', 'activ', 'inactiv'}:
        abort(400)
    pattern = '%' + search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    active = """EXISTS (SELECT 1 FROM public.abonamente a WHERE a.id_membru=m.id_membru
        AND a.status='ACTIV' AND a.data_start<=CURRENT_DATE AND a.data_sfarsit>CURRENT_DATE)"""
    where = ' WHERE (m.nume ILIKE %s OR m.prenume ILIKE %s OR m.email ILIKE %s)'
    if selected != 'toti':
        where += ' AND ' + (active if selected == 'activ' else 'NOT ' + active)
    db = get_db()
    total = db.execute('SELECT count(*) AS n FROM public.membri m' + where, (pattern,) * 3).fetchone()['n']
    page = min(max(1, request.args.get('pagina', 1, type=int)), max(1, (total + 19) // 20))
    rows = db.execute('SELECT m.*, ' + active + ' AS abonament_activ FROM public.membri m' + where +
                      ' ORDER BY m.id_membru DESC LIMIT 20 OFFSET %s', (pattern,) * 3 + ((page - 1) * 20,)).fetchall()
    return json_result({'members': rows, 'page': page, 'total': total})


@bp.get('/membri/<int:member_id>/istoric')
@admin_required
def member_history(member_id):
    db = get_db()
    member = db.execute('SELECT * FROM public.membri WHERE id_membru=%s', (member_id,)).fetchone()
    if member is None:
        abort(404)
    history = {'member': member}
    history['subscriptions'] = db.execute('''SELECT a.*,t.denumire FROM public.abonamente a
        JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip WHERE a.id_membru=%s
        ORDER BY a.data_start DESC LIMIT 100''', (member_id,)).fetchall()
    history['payments'] = db.execute(finance.PAYMENTS + ' WHERE a.id_membru=%s ORDER BY p.data_plata DESC LIMIT 200', (member_id,)).fetchall()
    history['reservations'] = db.execute('''SELECT r.status,c.denumire,c.data_ora_start FROM public.rezervari_clase r
        JOIN public.clase_fitness c ON c.id_clasa=r.id_clasa WHERE r.id_membru=%s
        ORDER BY c.data_ora_start DESC LIMIT 200''', (member_id,)).fetchall()
    history['appointments'] = db.execute('''SELECT p.data_ora_start,p.durata_minute,p.status,a.nume,a.prenume
        FROM public.programari_personale p JOIN public.antrenori a ON a.id_antrenor=p.id_antrenor
        WHERE p.id_membru=%s ORDER BY p.data_ora_start DESC LIMIT 200''', (member_id,)).fetchall()
    return json_result(history)


@bp.route('/plati/nou', methods=['GET', 'POST'])
@admin_required
def create_payment():
    db = get_db()
    if request.method == 'POST':
        try:
            subscription_id = activities.positive_id(request.form.get('id_abonament', ''))
            amount = Decimal(request.form.get('suma', '').replace(',', '.'))
            if not amount.is_finite() or not 0 < amount <= Decimal('99999999.99') or amount != amount.quantize(Decimal('.01')):
                raise ValueError('Suma trebuie să fie pozitivă, cu maximum două zecimale.')
            paid_at = datetime.fromisoformat(request.form.get('data_plata', ''))
            if paid_at.tzinfo is not None or paid_at > datetime.now():
                raise ValueError('Data plății trebuie să fie cel târziu acum, în ora locală a sălii.')
            method = request.form.get('metoda_plata')
            status = request.form.get('status_plata')
            if method not in {'CASH', 'CARD', 'TRANSFER'} or status not in {'EFECTUATA', 'IN_ASTEPTARE', 'RESPINSA'}:
                raise ValueError('Metoda sau statusul plății este invalid.')
            if request.form.get('confirm') != 'da':
                raise ValueError('Confirmă înregistrarea plății.')
            with db.transaction():
                if db.execute('SELECT id_abonament FROM public.abonamente WHERE id_abonament=%s FOR UPDATE', (subscription_id,)).fetchone() is None:
                    raise ValueError('Abonamentul nu mai există.')
                duplicate = db.execute('''SELECT id_plata FROM public.plati WHERE id_abonament=%s AND suma=%s
                    AND data_plata=%s AND metoda_plata=%s AND status_plata=%s LIMIT 1''',
                    (subscription_id, amount, paid_at, method, status)).fetchone()
                if duplicate:
                    raise ValueError('O plată identică este deja înregistrată. Verifică istoricul.')
                db.execute('''INSERT INTO public.plati (id_abonament,suma,data_plata,metoda_plata,status_plata)
                    VALUES (%s,%s,%s,%s,%s)''', (subscription_id, amount, paid_at, method, status))
            db.commit()
            return json_result(messages=[{'category': 'success', 'text': 'Plata a fost înregistrată.'}])
        except (ValueError, TypeError, InvalidOperation, OverflowError) as error:
            db.rollback()
            message = str(error) if isinstance(error, ValueError) and str(error) and not str(error).startswith(('invalid literal', 'Invalid isoformat')) else 'Verifică abonamentul, suma și data plății.'
            return json_result(status=422, messages=[{'category': 'danger', 'text': message}])
    rows = db.execute('''SELECT a.id_abonament,m.nume,m.prenume,t.denumire,a.data_start,a.data_sfarsit
        FROM public.abonamente a JOIN public.membri m ON m.id_membru=a.id_membru
        JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip ORDER BY a.id_abonament DESC''').fetchall()
    return json_result({'subscriptions': rows})


PAYABLE_SUBSCRIPTIONS = '''SELECT a.id_abonament,t.denumire,t.pret,a.data_start,a.data_sfarsit
    FROM public.abonamente a JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip
    WHERE a.id_membru=%s AND a.status='ACTIV' AND a.data_sfarsit>CURRENT_DATE
      AND t.pret>0 AND NOT EXISTS (
        SELECT 1 FROM public.plati p WHERE p.id_abonament=a.id_abonament
        AND p.status_plata IN ('IN_ASTEPTARE','EFECTUATA'))'''


@bp.get('/plati/simulare')
@roles_required('MEMBRU')
def payable_subscriptions():
    subscriptions = get_db().execute(
        PAYABLE_SUBSCRIPTIONS + ' ORDER BY a.data_start,a.id_abonament',
        (g.user['id_membru'],),
    ).fetchall()
    return json_result({'subscriptions': subscriptions})


@bp.post('/plati/simulare/<int:subscription_id>')
@roles_required('MEMBRU')
def simulate_payment(subscription_id):
    if not 1 <= subscription_id <= 2147483647:
        abort(404)
    db = get_db()
    member_id = g.user['id_membru']
    try:
        displayed_price = Decimal(request.form.get('pret_afisat', ''))
    except InvalidOperation:
        abort(400)
    if not displayed_price.is_finite():
        abort(400)
    with db.transaction():
        own_subscription = db.execute('''SELECT id_abonament FROM public.abonamente
            WHERE id_abonament=%s AND id_membru=%s FOR UPDATE''',
            (subscription_id, member_id)).fetchone()
        if own_subscription is None:
            abort(404)
        subscription = db.execute(PAYABLE_SUBSCRIPTIONS + ' AND a.id_abonament=%s',
                                  (member_id, subscription_id)).fetchone()
        if subscription is None:
            return json_result(status=422, messages=[{'category': 'danger',
                'text': 'Abonamentul nu mai este disponibil pentru plată sau are deja o plată în așteptare ori efectuată.'}])
        if subscription['pret'] != displayed_price:
            return json_result(status=422, messages=[{'category': 'danger',
                'text': 'Prețul abonamentului s-a schimbat. Reîncarcă lista și verifică suma nouă.'}])
        db.execute('''INSERT INTO public.plati (id_abonament,suma,metoda_plata,status_plata)
            VALUES (%s,%s,'CARD','IN_ASTEPTARE')''', (subscription_id, subscription['pret']))
    db.commit()
    return json_result(status=201, messages=[{'category': 'success',
        'text': 'Plata simulată a fost trimisă spre confirmare.'}])


@bp.post('/plati/<int:payment_id>/confirmare')
@admin_required
def confirm_payment(payment_id):
    if not 1 <= payment_id <= 2147483647:
        abort(404)
    db = get_db()
    with db.transaction():
        updated = db.execute('''UPDATE public.plati SET status_plata='EFECTUATA',data_plata=LOCALTIMESTAMP
            WHERE id_plata=%s AND status_plata='IN_ASTEPTARE' RETURNING id_plata''',
            (payment_id,)).fetchone()
        if updated is None:
            return json_result(status=422, messages=[{'category': 'danger',
                'text': 'Plata nu mai este în așteptare sau nu există.'}])
    db.commit()
    return json_result(messages=[{'category': 'success', 'text': 'Plata a fost confirmată.'}])


@bp.route('/antrenori/<int:trainer_id>/specializari', methods=['GET', 'POST'])
@roles_required('ADMIN', 'ANTRENOR')
def specializations(trainer_id):
    if g.user['rol'] == 'ANTRENOR' and trainer_id != g.user['id_antrenor']:
        abort(404)
    db = get_db()
    trainer = db.execute('SELECT id_antrenor,nume,prenume FROM public.antrenori WHERE id_antrenor=%s', (trainer_id,)).fetchone()
    if trainer is None:
        abort(404)
    if request.method == 'POST':
        if g.user['rol'] != 'ADMIN':
            abort(403)
        try:
            ids = sorted({activities.positive_id(value) for value in request.form.getlist('specializari')})
            with db.transaction():
                db.execute('SELECT id_antrenor FROM public.antrenori WHERE id_antrenor=%s FOR UPDATE', (trainer_id,))
                valid = db.execute('SELECT id_specializare FROM public.specializari WHERE id_specializare=ANY(%s) FOR SHARE', (ids,)).fetchall()
                if len(valid) != len(ids):
                    raise ValueError('Selectează specializări existente.')
                db.execute('DELETE FROM public.antrenori_specializari WHERE id_antrenor=%s', (trainer_id,))
                for specialization_id in ids:
                    db.execute('INSERT INTO public.antrenori_specializari (id_antrenor,id_specializare) VALUES (%s,%s)', (trainer_id, specialization_id))
            db.commit()
        except (ValueError, TypeError):
            db.rollback()
            return json_result(status=422, messages=[{'category': 'danger', 'text': 'Selectează specializări existente.'}])
    available = db.execute('SELECT id_specializare,denumire,descriere FROM public.specializari ORDER BY denumire').fetchall()
    selected = db.execute('SELECT id_specializare FROM public.antrenori_specializari WHERE id_antrenor=%s', (trainer_id,)).fetchall()
    return json_result({'trainer': trainer, 'available': available, 'selected': [row['id_specializare'] for row in selected]})


@bp.route('/antrenori/specializari/nou', methods=['GET', 'POST'])
@admin_required
def create_specialization():
    if request.method == 'GET':
        return json_result({'values': {}})
    name = request.form.get('denumire', '').strip()
    description = request.form.get('descriere', '').strip()
    if not name or len(name) > 100 or len(description) > 10000:
        return json_result(status=422, messages=[{'category': 'danger', 'text': 'Denumirea acceptă 1–100 de caractere, descrierea maximum 10000.'}])
    db = get_db()
    try:
        with db.transaction():
            db.execute('INSERT INTO public.specializari (denumire,descriere) VALUES (%s,%s)', (name, description or None))
        db.commit()
    except UniqueViolation:
        db.rollback()
        return json_result(status=422, messages=[{'category': 'danger', 'text': 'Specializarea există deja.'}])
    return json_result(messages=[{'category': 'success', 'text': 'Specializarea a fost adăugată în catalog.'}])


@bp.post('/abonamente/<int:subscription_id>/status')
@admin_required
def subscription_status(subscription_id):
    status = request.form.get('status')
    if status not in {'ACTIV', 'SUSPENDAT', 'ANULAT'}:
        abort(400)
    db = get_db()
    owner = db.execute('SELECT id_membru FROM public.abonamente WHERE id_abonament=%s', (subscription_id,)).fetchone()
    if owner is None:
        abort(404)
    try:
        with db.transaction():
            # Aceeași ordine de blocare ca la activare: membru, apoi abonament.
            db.execute('SELECT id_membru FROM public.membri WHERE id_membru=%s FOR UPDATE', (owner['id_membru'],))
            current = db.execute('SELECT * FROM public.abonamente WHERE id_abonament=%s FOR UPDATE', (subscription_id,)).fetchone()
            if current is None:
                abort(404)
            if current['status'] in {'ANULAT', 'EXPIRAT'} or current['data_sfarsit'] <= date.today():
                raise ValueError('Abonamentul încheiat sau anulat nu poate fi redeschis. Creează un abonament nou.')
            if status == 'ACTIV':
                overlap = db.execute("""SELECT id_abonament FROM public.abonamente WHERE id_membru=%s
                    AND id_abonament<>%s AND status='ACTIV' AND data_start<%s AND data_sfarsit>%s LIMIT 1""",
                    (owner['id_membru'], subscription_id, current['data_sfarsit'], current['data_start'])).fetchone()
                if overlap:
                    raise ValueError('Reactivarea ar suprapune un alt abonament activ.')
            db.execute('UPDATE public.abonamente SET status=%s WHERE id_abonament=%s AND id_membru=%s',
                       (status, subscription_id, owner['id_membru']))
        db.commit()
    except ValueError as error:
        db.rollback()
        return json_result(status=422, messages=[{'category': 'danger', 'text': str(error)}])
    return json_result(messages=[{'category': 'success', 'text': 'Statusul abonamentului a fost actualizat. Perioada și plățile rămân în istoric.'}])


def notifications_data():
    db = get_db()
    role = g.user['rol']
    # Filtrul proprietarului se aplică în SQL, înainte de LIMIT.
    query = '''SELECT p.id_programare,p.data_ora_start,p.durata_minute,
        m.nume AS membru_nume,m.prenume AS membru_prenume,
        a.nume AS antrenor_nume,a.prenume AS antrenor_prenume
        FROM public.programari_personale p JOIN public.membri m ON m.id_membru=p.id_membru
        JOIN public.antrenori a ON a.id_antrenor=p.id_antrenor
        WHERE p.status='PROGRAMATA' AND p.data_ora_start>CURRENT_TIMESTAMP
        AND p.data_ora_start<=CURRENT_TIMESTAMP+interval '7 days' '''
    params = ()
    if role in {'MEMBRU', 'ANTRENOR'}:
        column = 'id_membru' if role == 'MEMBRU' else 'id_antrenor'
        query += f' AND p.{column}=%s'
        params = (g.user[column],)
    upcoming = db.execute(query + ' ORDER BY p.data_ora_start LIMIT 20', params).fetchall()
    expiring = []
    if role in {'ADMIN', 'MEMBRU'}:
        query = '''SELECT a.id_abonament,t.denumire,a.data_sfarsit,m.nume,m.prenume,
            a.data_sfarsit-CURRENT_DATE AS zile_ramase FROM public.abonamente a
            JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip
            JOIN public.membri m ON m.id_membru=a.id_membru
            WHERE a.status='ACTIV' AND a.data_start<=CURRENT_DATE
            AND a.data_sfarsit>CURRENT_DATE AND a.data_sfarsit<=CURRENT_DATE+7'''
        params = ()
        if role == 'MEMBRU':
            query += ' AND a.id_membru=%s'
            params = (g.user['id_membru'],)
        expiring = db.execute(query + ' ORDER BY a.data_sfarsit,a.id_abonament LIMIT 20', params).fetchall()
    return {'upcoming': upcoming, 'expiring': expiring}


@bp.get('/notificari')
@login_required
def notifications():
    return json_result(notifications_data())


# Adaptoare explicite: metodele, permisiunile și tranzacțiile sunt cele existente.
routes = [
    ('/login', auth.login, ['POST']), ('/logout', auth.logout, ['POST']),
    ('/membri/nou', views.member_form, ['GET', 'POST']),
    ('/membri/<int:member_id>/editare', views.member_form, ['GET', 'POST']),
    ('/antrenori', staff.index, ['GET']), ('/antrenori/nou', staff.form, ['GET', 'POST']),
    ('/antrenori/<int:trainer_id>/editare', staff.form, ['GET', 'POST']),
    ('/abonamente', subscriptions.index, ['GET']), ('/abonamente/alegere', subscriptions.choose, ['POST']),
    ('/abonamente/tipuri/nou', subscriptions.create_plan, ['GET', 'POST']),
    ('/abonamente/tipuri/<int:plan_id>/editare', subscriptions.create_plan, ['GET', 'POST']),
    ('/clase', activities.classes, ['GET']), ('/calendar', activities.calendar_view, ['GET']),
    ('/clase/nou', activities.class_form, ['GET', 'POST']),
    ('/clase/<int:class_id>/editare', activities.class_form, ['GET', 'POST']),
    ('/clase/<int:class_id>/participanti', activities.participants, ['GET']),
    ('/clase/<int:class_id>/rezervare', activities.reserve, ['POST']),
    ('/rezervari/<int:reservation_id>/anulare', activities.cancel_reservation, ['POST']),
    ('/programari', activities.appointments, ['GET']),
    ('/programari/nou', activities.appointment_form, ['GET', 'POST']),
    ('/programari/<int:appointment_id>/status', activities.appointment_status, ['POST']),
    ('/plati', finance.payments, ['GET']), ('/rapoarte/plati.csv', finance.payments_csv, ['GET']),
    ('/conturi', accounts.index, ['GET']), ('/conturi/nou/<role>', accounts.create, ['GET', 'POST']),
    ('/conturi/<int:user_id>/editare', accounts.edit, ['GET', 'POST']),
    ('/conturi/<int:user_id>/activare', accounts.activate, ['POST']),
    ('/planuri', workouts.index, ['GET']),
    ('/planuri', workouts.save, ['POST']),
    ('/planuri/<int:plan_id>', workouts.detail, ['GET']),
    ('/planuri/<int:plan_id>', workouts.save, ['POST']),
    ('/planuri/<int:plan_id>/stergere', workouts.delete, ['POST']),
]
for index, (rule, view, methods) in enumerate(routes):
    bp.add_url_rule(rule, endpoint=f'adapter_{index}', view_func=view, methods=methods)
bp.add_url_rule('/inscriere', view_func=email_accounts.register_member, methods=['POST'])
for purpose in ('confirmare', 'resetare'):
    bp.add_url_rule('/' + purpose + '/solicita', view_func=email_accounts.request_link,
                    defaults={'purpose': purpose}, methods=['POST'])
    bp.add_url_rule('/' + purpose, view_func=email_accounts.consume,
                    defaults={'purpose': purpose}, methods=['POST'])


def register(app):
    app.register_blueprint(bp)

    @app.before_request
    def require_api_session():
        if request.path.startswith('/api/v1/') and request.endpoint not in {
            'api.current_session', 'api.adapter_0', 'api.register_member', 'api.request_link', 'api.consume'
        } and g.user is None:
            return json_result(status=401, messages=[{'category': 'danger', 'text': 'Sesiunea a expirat. Autentifică-te din nou.'}])

    @app.after_request
    def api_redirect(response):
        if request.path.startswith('/api/v1/') and 300 <= response.status_code < 400:
            messages = [{'category': category, 'text': message} for category, message in get_flashed_messages(with_categories=True)]
            failed = any(m['category'] in {'danger', 'warning'} for m in messages)
            result, status = json_result(status=422 if failed else 200, messages=messages)
            result.status_code = status
            return result
        return response

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        if request.path.startswith('/api/v1/'):
            return json_result(status=400, messages=[{'category': 'danger', 'text': 'Formularul a expirat. Reîncarcă pagina înainte de a încerca din nou.'}])
        from flask import render_template
        return render_template('error.html', message='Formular expirat. Reîncarcă pagina.'), 400

    # Înregistrarea pe cod păstrează răspunsurile HTML ale paginilor existente.
    for code, message in [(400, 'Cerere invalidă.'), (401, 'Autentificare necesară.'),
                          (403, 'Nu ai permisiunea de a accesa această pagină.'),
                          (404, 'Pagina sau înregistrarea nu există.'), (405, 'Metodă nepermisă.'),
                          (503, 'Serviciul de e-mail este momentan indisponibil.'), (429, 'Prea multe cereri. Încearcă din nou peste zece minute.'), (413, 'Formularul este prea mare.')]:
        def handler(error, message=message):
            if request.path.startswith('/api/v1/'):
                return json_result(status=error.code, messages=[{'category': 'danger', 'text': message}])
            from flask import render_template
            return render_template('error.html', message=message), error.code
        app.register_error_handler(code, handler)

    frontend_dist = Path(app.root_path).parents[1] / 'frontend' / 'dist'

    @app.get('/interfata/')
    def react_index():
        return send_from_directory(frontend_dist, 'index.html')

    @app.get('/interfata/<path:filename>')
    def react_asset(filename):
        return send_from_directory(frontend_dist, filename)
