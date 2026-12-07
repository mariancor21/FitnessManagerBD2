from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, redirect, request, url_for
from psycopg.errors import ForeignKeyViolation, UniqueViolation

from .auth import admin_required
from .db import get_db
from .responses import render_template

bp = Blueprint('staff', __name__)


@bp.get('/antrenori')
@admin_required
def index():
    rows = get_db().execute('SELECT * FROM public.antrenori ORDER BY nume, prenume LIMIT 200').fetchall()
    return render_template('staff.html', trainers=rows)


@bp.route('/antrenori/nou', methods=['GET', 'POST'])
@bp.route('/antrenori/<int:trainer_id>/editare', methods=['GET', 'POST'])
@admin_required
def form(trainer_id=None):
    db = get_db()
    values = {'data_angajare': date.today()}
    if trainer_id is not None:
        values = db.execute('SELECT * FROM public.antrenori WHERE id_antrenor=%s', (trainer_id,)).fetchone()
        if values is None:
            abort(404)
    if request.method == 'POST':
        values = {k: request.form.get(k, '').strip() for k in
                  ('nume', 'prenume', 'email', 'telefon', 'data_angajare', 'salariu')}
        errors = []
        for key, limit in [('nume', 50), ('prenume', 50), ('email', 100), ('telefon', 20)]:
            if len(values[key]) > limit or (key != 'telefon' and not values[key]):
                errors.append(f'Câmpul {key} este invalid (maximum {limit} caractere).')
        if values['email'].count('@') != 1 or not all(values['email'].split('@')) or any(c.isspace() for c in values['email']):
            errors.append('Adresa de email este invalidă.')
        try:
            hired = date.fromisoformat(values['data_angajare'])
            if hired > date.today():
                raise ValueError
        except ValueError:
            errors.append('Data angajării trebuie să fie o dată validă, cel târziu astăzi.')
        salary = None
        try:
            if values['salariu']:
                salary = Decimal(values['salariu'].replace(',', '.'))
                if not salary.is_finite() or not 0 <= salary <= Decimal('99999999.99') or salary != salary.quantize(Decimal('.01')):
                    raise ValueError
        except (ValueError, InvalidOperation):
            errors.append('Salariul trebuie să fie pozitiv sau zero, cu maximum două zecimale.')
        if not errors:
            try:
                with db.transaction():
                    params = (values['nume'], values['prenume'], values['email'], values['telefon'] or None, hired, salary)
                    if trainer_id is None:
                        db.execute('''INSERT INTO public.antrenori (nume,prenume,email,telefon,data_angajare,salariu)
                            VALUES (%s,%s,%s,%s,%s,%s)''', params)
                    else:
                        result = db.execute('''UPDATE public.antrenori SET nume=%s,prenume=%s,email=%s,
                            telefon=%s,data_angajare=%s,salariu=%s WHERE id_antrenor=%s RETURNING id_antrenor''', params + (trainer_id,)).fetchone()
                        if result is None:
                            abort(404)
                db.commit()
                flash('Datele antrenorului au fost salvate.', 'success')
                return redirect(url_for('staff.index'))
            except UniqueViolation:
                db.rollback()
                errors.append('Există deja un antrenor cu acest email.')
        for error in errors:
            flash(error, 'danger')
    return render_template('staff_form.html', values=values, trainer_id=trainer_id)


@bp.route('/antrenori/<int:trainer_id>/stergere', methods=['GET', 'POST'])
@admin_required
def delete(trainer_id):
    db = get_db()
    trainer = db.execute('SELECT id_antrenor,nume,prenume FROM public.antrenori WHERE id_antrenor=%s', (trainer_id,)).fetchone()
    if trainer is None:
        abort(404)
    if request.method == 'POST':
        try:
            with db.transaction():
                db.execute('DELETE FROM public.antrenori WHERE id_antrenor=%s', (trainer_id,))
            db.commit()
            flash('Antrenorul a fost șters.', 'success')
        except ForeignKeyViolation:
            db.rollback()
            flash('Antrenorul are cont, clase, programări sau specializări asociate. Ștergerea a fost refuzată.', 'warning')
        return redirect(url_for('staff.index'))
    return render_template('confirm.html', heading='Ștergi antrenorul?',
                           detail=f'{trainer["nume"]} {trainer["prenume"]}', back=url_for('staff.index'))
