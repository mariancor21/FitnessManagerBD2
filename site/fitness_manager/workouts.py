import json
import re
from decimal import Decimal

from flask import abort, g, request

from .auth import roles_required
from .db import get_db
from .responses import json_result


def clean_text(value, limit, *, required=False):
    if not isinstance(value, str):
        raise ValueError
    value = value.strip()
    if len(value) > limit or '\x00' in value or (required and not value):
        raise ValueError
    return value


def whole_number(value, minimum, maximum):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,4}', value):
        raise ValueError
    number = int(value)
    if not minimum <= number <= maximum:
        raise ValueError
    return number


def exercise_values(item):
    if not isinstance(item, dict):
        raise ValueError
    weight = clean_text(item.get('greutate_kg', ''), 7).replace(',', '.')
    if weight and not re.fullmatch(r'[0-9]{1,4}(?:\.[0-9]{1,2})?', weight):
        raise ValueError
    rest = item.get('pauza_secunde', '')
    return (
        clean_text(item.get('nume'), 100, required=True),
        whole_number(item.get('serii'), 1, 100),
        whole_number(item.get('repetari'), 1, 1000),
        Decimal(weight) if weight else None,
        whole_number(rest, 0, 3600) if rest != '' else None,
    )


@roles_required('MEMBRU')
def index():
    plans = get_db().execute('''SELECT p.id_plan,p.nume,p.descriere,count(e.id_exercitiu) AS numar_exercitii
        FROM public.planuri_antrenament p
        LEFT JOIN public.exercitii_plan e ON e.id_plan=p.id_plan
        WHERE p.id_membru=%s GROUP BY p.id_plan ORDER BY p.id_plan DESC''',
        (g.user['id_membru'],)).fetchall()
    return json_result({'plans': plans})


@roles_required('MEMBRU')
def detail(plan_id):
    if not 1 <= plan_id <= 2147483647:
        abort(404)
    plan = get_db().execute('''SELECT p.id_plan,p.nume,p.descriere,
        COALESCE((SELECT jsonb_agg(jsonb_build_object('nume',e.nume,'serii',e.serii,
            'repetari',e.repetari,'greutate_kg',e.greutate_kg::text,'pauza_secunde',e.pauza_secunde)
            ORDER BY e.ordine) FROM public.exercitii_plan e WHERE e.id_plan=p.id_plan), '[]'::jsonb) AS exercises
        FROM public.planuri_antrenament p WHERE p.id_plan=%s AND p.id_membru=%s''',
        (plan_id, g.user['id_membru'])).fetchone()
    if plan is None:
        abort(404)
    return json_result(plan)


@roles_required('MEMBRU')
def save(plan_id=None):
    if plan_id is not None and not 1 <= plan_id <= 2147483647:
        abort(404)
    try:
        name = clean_text(request.form.get('nume'), 100, required=True)
        description = clean_text(request.form.get('descriere', ''), 1000)
        items = json.loads(request.form.get('exercitii', '[]'))
        if not isinstance(items, list) or len(items) > 40:
            raise ValueError
    except (ValueError, RecursionError):
        return json_result(status=422, messages=[{'category': 'danger',
            'text': 'Introdu un nume valid, o descriere de maximum 1000 de caractere și cel mult 40 de exerciții.'}])
    exercises = []
    for position, item in enumerate(items, start=1):
        try:
            exercises.append(exercise_values(item))
        except ValueError:
            return json_result(status=422, messages=[{'category': 'danger',
                'text': f'Verifică numele, seriile, repetările, greutatea și pauza la exercițiul {position}.'}])
    db = get_db()
    member_id = g.user['id_membru']
    creating = plan_id is None
    with db.transaction():
        if creating:
            plan_id = db.execute('''INSERT INTO public.planuri_antrenament (id_membru,nume,descriere)
                VALUES (%s,%s,%s) RETURNING id_plan''', (member_id, name, description)).fetchone()['id_plan']
        else:
            updated = db.execute('''UPDATE public.planuri_antrenament SET nume=%s,descriere=%s
                WHERE id_plan=%s AND id_membru=%s RETURNING id_plan''',
                (name, description, plan_id, member_id)).fetchone()
            if updated is None:
                abort(404)
            db.execute('DELETE FROM public.exercitii_plan WHERE id_plan=%s', (plan_id,))
        if exercises:
            with db.cursor() as cursor:
                cursor.executemany('''INSERT INTO public.exercitii_plan
                    (id_plan,ordine,nume,serii,repetari,greutate_kg,pauza_secunde)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)''',
                    [(plan_id, position, *exercise) for position, exercise in enumerate(exercises, start=1)])
    db.commit()
    return json_result({'id_plan': plan_id}, 201 if creating else 200,
                       [{'category': 'success', 'text': 'Planul a fost salvat.'}])


@roles_required('MEMBRU')
def delete(plan_id):
    if not 1 <= plan_id <= 2147483647:
        abort(404)
    db = get_db()
    with db.transaction():
        deleted = db.execute('''DELETE FROM public.planuri_antrenament
            WHERE id_plan=%s AND id_membru=%s RETURNING id_plan''',
            (plan_id, g.user['id_membru'])).fetchone()
        if deleted is None:
            abort(404)
    db.commit()
    return json_result(messages=[{'category': 'success', 'text': 'Planul a fost șters.'}])
