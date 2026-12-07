"""Catalog și alegerea abonamentelor, folosind numai schema existentă."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, g, redirect, request, url_for
from psycopg.errors import UniqueViolation

from .auth import admin_required, login_required
from .db import get_db
from .responses import render_template

bp = Blueprint('subscriptions', __name__)


def subscription_access():
    if g.user['rol'] not in {'ADMIN', 'MEMBRU'}:
        abort(403)


@bp.get('/abonamente')
@login_required
def index():
    subscription_access()
    db = get_db()
    plans = db.execute('SELECT * FROM public.tipuri_abonamente ORDER BY pret, id_tip').fetchall()
    members = []
    query = '''SELECT a.*, t.denumire, t.pret, m.nume, m.prenume,
        CASE WHEN a.status='ACTIV' AND a.data_sfarsit<=CURRENT_DATE THEN 'EXPIRAT'
             ELSE a.status END AS status_afisat
        FROM public.abonamente a JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip
        JOIN public.membri m ON m.id_membru=a.id_membru'''
    if g.user['rol'] == 'MEMBRU':
        rows = db.execute(query + ' WHERE a.id_membru=%s ORDER BY a.id_abonament DESC LIMIT 100',
                          (g.user['id_membru'],)).fetchall()
    else:
        members = db.execute('SELECT id_membru, nume, prenume, email FROM public.membri ORDER BY nume, prenume, id_membru').fetchall()
        rows = db.execute(query + ' ORDER BY a.id_abonament DESC LIMIT 100').fetchall()
    return render_template('subscriptions.html', plans=plans, subscriptions=rows,
                           members=members, today=date.today())


@bp.post('/abonamente/alegere')
@login_required
def choose():
    subscription_access()
    try:
        plan_id = int(request.form.get('id_tip', ''))
        # Un MEMBRU nu poate trimite un alt id_membru pentru a opera pe alt profil.
        member_id = g.user['id_membru'] if g.user['rol'] == 'MEMBRU' else int(request.form.get('id_membru', ''))
        if not 1 <= plan_id <= 2147483647 or not 1 <= member_id <= 2147483647:
            raise ValueError
        start = date.fromisoformat(request.form.get('data_start', ''))
        if start < date.today():
            raise ValueError
        if request.form.get('confirm') != 'da':
            raise ValueError
    except (ValueError, TypeError):
        flash('Alege un membru, un tip de abonament și o dată de început cel mai devreme astăzi. Confirmă activarea.', 'danger')
        return redirect(url_for('subscriptions.index'))
    db = get_db()
    try:
        with db.transaction():
            # Serializăm alegerile aceluiași membru pentru a evita dublarea la două cereri simultane.
            if db.execute('SELECT id_membru FROM public.membri WHERE id_membru=%s FOR UPDATE', (member_id,)).fetchone() is None:
                raise ValueError('Membrul selectat nu mai există.')
            plan = db.execute('SELECT id_tip, durata_zile FROM public.tipuri_abonamente WHERE id_tip=%s FOR SHARE', (plan_id,)).fetchone()
            if plan is None:
                raise ValueError('Tipul de abonament selectat nu mai există.')
            try:
                end = start + timedelta(days=plan['durata_zile'])
            except OverflowError:
                raise ValueError('Durata abonamentului depășește intervalul de date acceptat.') from None
            overlap = db.execute('''SELECT id_abonament FROM public.abonamente WHERE id_membru=%s
                AND status='ACTIV' AND data_start<%s AND data_sfarsit>%s LIMIT 1''',
                (member_id, end, start)).fetchone()
            if overlap:
                raise ValueError('Există deja un abonament activ care se suprapune cu perioada aleasă. Nu a fost adăugat alt abonament.')
            db.execute('''INSERT INTO public.abonamente
                (id_membru,id_tip,data_start,data_sfarsit,status) VALUES (%s,%s,%s,%s,'ACTIV')''',
                (member_id, plan_id, start, end))
        db.commit()
        flash('Abonamentul a fost activat pentru perioada aleasă. Nu a fost înregistrată nicio plată.', 'success')
    except ValueError as error:
        db.rollback()
        flash(str(error), 'warning')
    return redirect(url_for('subscriptions.index'))


def plan_values(form):
    values = {key: form.get(key, '').strip() for key in ('denumire', 'durata_zile', 'pret', 'descriere')}
    errors = []
    if not values['denumire'] or len(values['denumire']) > 50:
        errors.append('Denumirea este obligatorie și acceptă maximum 50 de caractere.')
    try:
        days = int(values['durata_zile'])
        if not 1 <= days <= 3650:
            raise ValueError
    except ValueError:
        errors.append('Durata trebuie să fie un număr întreg între 1 și 3650 de zile.')
        days = None
    try:
        price = Decimal(values['pret'].replace(',', '.'))
        if not price.is_finite() or price < 0 or price > Decimal('99999999.99') or price != price.quantize(Decimal('.01')):
            raise ValueError
    except (InvalidOperation, ValueError):
        errors.append('Prețul trebuie să fie pozitiv sau zero, cu maximum două zecimale și opt cifre întregi.')
        price = None
    return values, days, price, errors


@bp.route('/abonamente/tipuri/nou', methods=['GET', 'POST'])
@bp.route('/abonamente/tipuri/<int:plan_id>/editare', methods=['GET', 'POST'])
@admin_required
def create_plan(plan_id=None):
    values = {}
    if plan_id is not None:
        values = get_db().execute('SELECT * FROM public.tipuri_abonamente WHERE id_tip=%s', (plan_id,)).fetchone()
        if values is None:
            abort(404)
    if request.method == 'POST':
        values, days, price, errors = plan_values(request.form)
        if not errors:
            db = get_db()
            try:
                with db.transaction():
                    params = (values['denumire'], days, price, values['descriere'] or None)
                    if plan_id is None:
                        db.execute('''INSERT INTO public.tipuri_abonamente (denumire,durata_zile,pret,descriere)
                            VALUES (%s,%s,%s,%s)''', params)
                    else:
                        db.execute('''UPDATE public.tipuri_abonamente SET denumire=%s,durata_zile=%s,pret=%s,
                            descriere=%s WHERE id_tip=%s''', params + (plan_id,))
                db.commit()
                flash('Tipul de abonament a fost adăugat în catalog.', 'success')
                return redirect(url_for('subscriptions.index'))
            except UniqueViolation:
                db.rollback()
                errors.append('Există deja un tip de abonament cu această denumire.')
        for error in errors:
            flash(error, 'danger')
    return render_template('plan_form.html', values=values, plan_id=plan_id)


@bp.route('/abonamente/tipuri/<int:plan_id>/stergere', methods=['GET', 'POST'])
@admin_required
def delete_plan(plan_id):
    from psycopg.errors import ForeignKeyViolation
    db = get_db()
    plan = db.execute('SELECT id_tip,denumire FROM public.tipuri_abonamente WHERE id_tip=%s', (plan_id,)).fetchone()
    if plan is None:
        abort(404)
    if request.method == 'POST':
        try:
            with db.transaction():
                db.execute('DELETE FROM public.tipuri_abonamente WHERE id_tip=%s', (plan_id,))
            db.commit()
            flash('Tipul de abonament a fost șters.', 'success')
        except ForeignKeyViolation:
            db.rollback()
            flash('Tipul este folosit de abonamente existente și nu poate fi șters.', 'warning')
        return redirect(url_for('subscriptions.index'))
    return render_template('confirm.html', heading='Ștergi tipul de abonament?', detail=plan['denumire'], back=url_for('subscriptions.index'))
