"""Inventar, profil de membru și suspendări calendaristice."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, g, request
from psycopg.errors import ExclusionViolation, ForeignKeyViolation

from .auth import roles_required, admin_required
from .db import get_db
from .responses import json_result

bp = Blueprint('extensii', __name__, url_prefix='/api/v1')


def conflict(text):
    return json_result(status=409, messages=[{'category': 'warning', 'text': text}])


@bp.get('/inventar')
@roles_required('ADMIN', 'ANTRENOR')
def inventory():
    db = get_db()
    items = db.execute('SELECT * FROM public.echipamente ORDER BY denumire,id_echipament').fetchall()
    history = db.execute('SELECT * FROM public.mentenanta ORDER BY data_interventie DESC,id_interventie DESC').fetchall()
    totals = {state: 0 for state in ('DISPONIBIL','DEFECT','MENTENANTA')}
    for item in items:
        totals[item['stare']] += item['cantitate']
    return json_result(dict(items=items, history=history, totals=totals))


@bp.post('/inventar')
@bp.post('/inventar/<int:item_id>')
@admin_required
def save_item(item_id=None):
    form = request.form
    name, location = (form.get(k, '').strip() for k in ('denumire','locatie'))
    category, state = form.get('categorie'), form.get('stare')
    try:
        count = int(form.get('cantitate',''))
        weight = Decimal(form['greutate_kg']) if form.get('greutate_kg') else None
        if (not 0 < count <= 2147483647 or weight is not None and
                (not weight.is_finite() or not 0 <= weight <= Decimal("999999.99") or weight != round(weight,2))):
            raise ValueError
    except (ValueError, InvalidOperation):
        abort(400)
    if (not 0 < len(name) <= 100 or not 0 < len(location) <= 100
            or category not in ('APARAT','GANTERA','DISC','BARA','ACCESORIU')
            or state not in ('DISPONIBIL','DEFECT','MENTENANTA')):
        abort(400)
    args = (name, location, category, state, count, weight)
    db = get_db()
    if item_id is None:
        row = db.execute('''INSERT INTO public.echipamente(denumire,locatie,categorie,stare,cantitate,greutate_kg)
            VALUES (%s,%s,%s,%s,%s,%s) RETURNING id_echipament''',args).fetchone()
    else:
        row = db.execute('''UPDATE public.echipamente SET denumire=%s,locatie=%s,categorie=%s,stare=%s,cantitate=%s,
            greutate_kg=%s WHERE id_echipament=%s RETURNING id_echipament''',args+(item_id,)).fetchone()
    if not row:
        abort(404)
    db.commit()
    return json_result(row)


@bp.post('/inventar/<int:item_id>/stergere')
@admin_required
def remove_item(item_id):
    db = get_db()
    try:
        if not db.execute('DELETE FROM public.echipamente WHERE id_echipament=%s RETURNING id_echipament',(item_id,)).fetchone():
            abort(404)
        db.commit()
    except ForeignKeyViolation:
        db.rollback()
        return conflict('Lotul are istoric de mentenanță și trebuie păstrat.')
    return json_result()


@bp.post('/inventar/<int:item_id>/mentenanta')
@admin_required
def maintenance(item_id):
    note = request.form.get('descriere','').strip()
    try:
        day = date.fromisoformat(request.form.get('data_interventie',''))
    except ValueError:
        abort(400)
    if not 0 < len(note) <= 1000 or day > date.today():
        abort(400)
    db = get_db()
    try:
        db.execute('INSERT INTO public.mentenanta(id_echipament,data_interventie,descriere) VALUES (%s,%s,%s)',(item_id,day,note))
        db.commit()
    except ForeignKeyViolation:
        db.rollback()
        abort(404)
    return json_result()


@bp.get('/profil')
@bp.get('/profil/<int:member_id>')
@roles_required('ADMIN','MEMBRU')
def profile(member_id=None):
    if g.user['rol']=='MEMBRU':
        if member_id not in (None,g.user['id_membru']):
            abort(403)
        member_id = g.user['id_membru']
    db = get_db()
    member = db.execute('''SELECT nume,prenume,data_inscriere,
        extract(year FROM age(CURRENT_DATE,data_inscriere))::int AS ani,
        extract(month FROM age(CURRENT_DATE,data_inscriere))::int AS luni
        FROM public.membri WHERE id_membru=%s''',(member_id,)).fetchone()
    if not member:
        abort(404)
    rows = db.execute('''SELECT *,status='ACTIV' AND CURRENT_DATE>=data_start AND CURRENT_DATE<data_sfarsit AS curent,
        greatest(0,data_sfarsit-CURRENT_DATE) AS zile_ramase FROM public.istoric_contracte
        WHERE id_membru=%s ORDER BY data_start DESC,id_abonament DESC''',(member_id,)).fetchall()
    return json_result(dict(member=member,contracts=rows,paid_days=sum(r['zile_contractate'] for r in rows if r['are_plata'])))


@bp.get('/inghetari')
@bp.get('/inghetari/membru/<int:member_id>')
@roles_required('MEMBRU','ADMIN')
def freezes(member_id=None):
    if g.user['rol']=='MEMBRU':
        if member_id not in (None,g.user['id_membru']):
            abort(403)
        member_id = g.user['id_membru']
    sql = """SELECT f.*,m.nume,m.prenume,u.username AS autor FROM public.inghetari f
        JOIN public.abonamente a USING(id_abonament) JOIN public.membri m USING(id_membru)
        JOIN public.utilizatori u ON u.id_utilizator=f.id_utilizator"""
    rows = get_db().execute(sql+(' WHERE m.id_membru=%s' if member_id is not None else '')+' ORDER BY id_cerere DESC',
                            (member_id,) if member_id is not None else ()).fetchall()
    return json_result(dict(requests=rows))


@bp.post('/inghetari/<int:subscription_id>/solicita')
@roles_required('MEMBRU')
def request_freeze(subscription_id):
    try:
        start = date.fromisoformat(request.form.get('inceput',''))
        days = int(request.form.get('zile',''))
        if not 1 <= days <= 5:
            raise ValueError
        end = start + timedelta(days=days)
    except (ValueError, OverflowError):
        return conflict('Alege între una și cinci zile consecutive.')
    db = get_db()
    mid = g.user['id_membru']
    try:
        db.execute('SELECT id_membru FROM public.membri WHERE id_membru=%s FOR UPDATE',(mid,))
        row = db.execute('SELECT * FROM public.abonamente WHERE id_abonament=%s AND id_membru=%s FOR UPDATE',
                         (subscription_id,mid)).fetchone()
        if not row:
            abort(404)
        if row['status']!='ACTIV' or not max(date.today(),row['data_start']) <= start < row['data_sfarsit']:
            return conflict('Alege un interval în perioada activă a contractului, începând cel mai devreme azi.')
        too_long = db.execute("""SELECT 1 FROM unnest((SELECT range_agg(perioada) FROM
            (SELECT daterange(inceput,sfarsit) AS perioada FROM public.inghetari WHERE id_abonament=%s
             UNION ALL SELECT daterange(%s,%s)) p)) r WHERE upper(r)-lower(r)>5 LIMIT 1""",
            (subscription_id,start,end)).fetchone()
        if too_long:
            return conflict('Înghețările consecutive pot totaliza cel mult cinci zile.')
        expiry = row['data_sfarsit'] + timedelta(days=days)
        if db.execute("""SELECT 1 FROM public.abonamente WHERE id_membru=%s AND status='ACTIV'
            AND id_abonament<>%s AND data_start<%s AND data_sfarsit>%s LIMIT 1""",
            (mid,row['id_abonament'],expiry,row['data_start'])).fetchone():
            return conflict('Prelungirea ar suprapune două abonamente active.')
        if db.execute("""SELECT 1 FROM public.programari_personale WHERE id_membru=%s AND status='PROGRAMATA'
            AND data_ora_start<%s AND data_ora_start+durata_minute*interval '1 minute'>%s
            UNION ALL SELECT 1 FROM public.rezervari_clase JOIN public.clase_fitness USING(id_clasa)
            WHERE id_membru=%s AND status='CONFIRMATA' AND data_ora_start<%s
            AND data_ora_start+durata_minute*interval '1 minute'>%s LIMIT 1""",(mid,end,start,mid,end,start)).fetchone():
            return conflict('Există o activitate rezervată în interval. Rezolvă conflictul înainte de înghețare.')
        db.execute('INSERT INTO public.inghetari(id_abonament,inceput,sfarsit,id_utilizator) VALUES (%s,%s,%s,%s)',
                   (subscription_id,start,end,g.user['id_utilizator']))
        db.execute('UPDATE public.abonamente SET data_sfarsit=%s WHERE id_abonament=%s',(expiry,subscription_id))
        db.commit()
    except ExclusionViolation:
        db.rollback()
        return conflict('Perioada este deja înghețată sau se suprapune.')
    except OverflowError:
        db.rollback()
        return conflict('Data expirării depășește intervalul acceptat.')
    return json_result({'data_sfarsit': expiry})
