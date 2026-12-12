"""Contracte API și operații reale simulate; nu conectează PostgreSQL."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import psycopg
import pytest
from fitness_manager import api as api_module
from test_app import signed_in, user


@pytest.fixture
def api_world(db, monkeypatch):
    monkeypatch.setattr(api_module, 'get_db', lambda: db)
    state = {'user': user(), 'duplicate': False, 'subscription': True}
    def execute(query, params=None):
        out = Mock()
        out.fetchone.return_value = None
        out.fetchall.return_value = []
        out.fetchmany.return_value = []
        if query.startswith('SELECT u.*, r.denumire'):
            out.fetchone.return_value = state['user']
        elif query.startswith('SELECT count(*) AS n'):
            out.fetchone.return_value = {'n': 0}
        elif query.startswith('SELECT coalesce(sum(suma)'):
            out.fetchone.return_value = {'total': Decimal('123.40')}
        elif query.startswith('SELECT\n'):
            out.fetchone.return_value = {'membri': 0, 'abonamente': 0, 'clase': 0, 'programari': 0, 'rezervari': 0}
        elif query.startswith('SELECT id_abonament FROM public.abonamente'):
            out.fetchone.return_value = {'id_abonament': 3} if state['subscription'] else None
        elif query.startswith('SELECT id_plata FROM public.plati'):
            out.fetchone.return_value = {'id_plata': 8} if state['duplicate'] else None
        elif query.startswith('SELECT * FROM public.membri WHERE'):
            out.fetchone.return_value = {'id_membru': 7, 'nume': 'Test', 'prenume': 'Exemplu', 'data_inscriere': date(2026, 1, 1)}
        elif query.startswith('SELECT id_antrenor,nume,prenume FROM public.antrenori WHERE'):
            out.fetchone.return_value = {'id_antrenor': 8, 'nume': 'Test', 'prenume': 'Antrenor'}
        return out
    db.execute.side_effect = execute
    return state


def token(client):
    response = client.get('/api/v1/session')
    assert response.status_code == 200
    return response.json['data']['csrf_token']


def test_anonymous_session_and_auth_required(client):
    assert client.get('/api/v1/session').json['data']['user'] is None
    response = client.get('/api/v1/dashboard')
    assert response.status_code == 401
    assert response.is_json
    assert 'Location' not in response.headers


@pytest.fixture
def registration_form():
    return {'username': 'membru_nou', 'email': 'Nou@Example.com',
            'nume': 'Exemplu', 'prenume': 'Membru',
            'password': 'test-password-123', 'password_confirm': 'test-password-123'}


def test_public_registration_is_member_only(client, db, registration_form, monkeypatch):
    from fitness_manager import email_accounts
    sender = Mock()
    monkeypatch.setattr(email_accounts.mail_delivery, 'deliver', sender)
    db.execute.return_value.fetchone.side_effect = [None, {'id': 71}, {'id_utilizator': 19}]
    response = client.post('/api/v1/inscriere', data={
        **registration_form, 'role': 'ADMIN', 'activ': 'da', 'profile_id': '42',
    }, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 202
    insert = next(c for c in db.execute.call_args_list if 'INSERT INTO public.utilizatori' in c.args[0])
    assert insert.args[1][:2] == ('membru_nou', 'nou@example.com')
    assert insert.args[1][2].startswith('scrypt:')
    assert insert.args[1][3:] == (71, None, False, True, 'MEMBRU')
    sender.assert_called_once()
    assert client.get('/api/v1/session').json['data']['user'] is None
    response = client.post('/api/v1/inscriere/antrenor', data=registration_form,
                           headers={'X-CSRFToken': token(client)})
    assert response.status_code in (401, 404)


def test_public_registration_keeps_an_existing_profile_untouched(client, db, registration_form):
    db.execute.return_value.fetchone.return_value = {'exists': 1}
    response = client.post('/api/v1/inscriere', data=registration_form,
                           headers={'X-CSRFToken': token(client)})
    assert response.status_code == 202
    assert db.execute.call_count == 1
    assert 'lower(email)' in db.execute.call_args.args[0]


def test_public_registration_requires_csrf(client, db, registration_form):
    assert client.post('/api/v1/inscriere', data=registration_form).status_code == 400
    db.execute.assert_not_called()


def test_account_filters_and_pagination_apply_in_sql(client, db, api_world):
    signed_in(client)
    response = client.get('/api/v1/conturi?rol=ANTRENOR&stare=inactiv&q=Ana&pagina=2')

    assert response.status_code == 200
    assert response.json['data'] == {'accounts': [], 'page': 2, 'has_next': False}
    query, params = db.execute.call_args.args
    assert 'r.denumire=%s AND u.activ=%s' in query
    assert params == ('ANTRENOR', False, 'Ana', 'Ana', 21, 20)


@pytest.mark.parametrize(('role', 'status'), [('ADMIN', 200), ('MEMBRU', 403), ('ANTRENOR', 403)])
def test_only_admin_can_activate_an_account(client, db, api_world, role, status):
    api_world['user'] = user(role)
    original = db.execute.side_effect

    def execute(query, params=None):
        result = original(query, params)
        if query.startswith('UPDATE public.utilizatori'):
            result.fetchone.return_value = {'id_utilizator': 9}
        return result

    db.execute.side_effect = execute
    signed_in(client)
    response = client.post('/api/v1/conturi/9/activare', headers={'X-CSRFToken': token(client)})
    assert response.status_code == status
    updates = [call for call in db.execute.call_args_list if call.args[0].startswith('UPDATE')]
    if role == 'ADMIN':
        assert len(updates) == 1
        query, params = updates[0].args
        assert "r.denumire='MEMBRU'" in query and "r.denumire='ANTRENOR'" in query
        assert params == (9,)
        db.commit.assert_called_once()
    else:
        assert not updates

@pytest.mark.parametrize('role', ['ADMIN', 'ANTRENOR', 'MEMBRU'])
def test_api_login_uses_database_role_and_rotates_csrf(client, db, api_world, role):
    api_world['user'] = user(role)
    old = token(client)
    response = client.post('/api/v1/login', data={'username': 'test_admin', 'password': 'test-password-123', 'role': 'ADMIN'}, headers={'X-CSRFToken': old})
    assert response.status_code == 200
    current = client.get('/api/v1/session').json['data']
    assert current['user']['rol'] == role
    assert current['csrf_token'] != old
    assert 'parola_hash' not in str(current)
    assert 'email' not in current['user']
    assert client.post('/api/v1/logout', headers={'X-CSRFToken': current['csrf_token']}).status_code == 200
    assert client.get('/api/v1/session').json['data']['user'] is None


@pytest.mark.parametrize('changes', [{'activ': False}, {'rol': 'MEMBRU', 'id_membru': None}, {'parola_hash': '!DEMO!'}])
def test_api_rejects_inactive_or_invalid_accounts(client, db, api_world, changes):
    api_world['user'] = user(**changes)
    response = client.post('/api/v1/login', data={'username': 'test_admin', 'password': 'test-password-123'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert client.get('/api/v1/session').json['data']['user'] is None


def test_api_rejects_missing_csrf_and_wrong_password(client, api_world):
    assert client.post('/api/v1/login', data={}).status_code == 400
    response = client.post('/api/v1/login', data={'username': 'test_admin', 'password': 'wrong'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert response.json['messages']


@pytest.mark.parametrize('role', ['MEMBRU', 'ANTRENOR'])
@pytest.mark.parametrize('path', ['/membri', '/membri/7/istoric', '/membri/nou', '/antrenori', '/plati/nou', '/conturi', '/rapoarte', '/rapoarte/evolutie.csv'])
def test_api_admin_pages_denied(client, db, api_world, role, path):
    signed_in(client)
    api_world['user'] = user(role)
    response = client.get('/api/v1' + path)
    assert response.status_code == 403
    assert response.is_json
    assert not any(c.args[0].startswith(('INSERT', 'UPDATE', 'DELETE')) for c in db.execute.call_args_list)


@pytest.mark.parametrize('path', ['/abonamente', '/plati'])
def test_trainer_cannot_access_finances(client, api_world, path):
    signed_in(client)
    api_world['user'] = user('ANTRENOR')
    assert client.get('/api/v1' + path).status_code == 403


@pytest.mark.parametrize('role', ['ADMIN', 'ANTRENOR', 'MEMBRU'])
def test_dashboard_and_notifications_are_scoped(client, db, api_world, role):
    signed_in(client)
    api_world['user'] = user(role)
    response = client.get('/api/v1/dashboard')
    assert response.status_code == 200
    payload = response.json['data']
    assert payload['notifications'] == {'upcoming': [], 'expiring': []}
    calls = db.execute.call_args_list
    queries = [c.args[0] for c in calls]
    if role == 'ADMIN':
        assert payload['revenue']['total'] == '123.40'
        assert any('generate_series' in q and "status_plata='EFECTUATA'" in q for q in queries)
    else:
        assert 'series' not in payload
        assert 'revenue' not in payload
        column, owner = ('id_membru', 7) if role == 'MEMBRU' else ('id_antrenor', 8)
        upcoming = next(c for c in calls if c.args[0].startswith('SELECT p.id_programare,p.data_ora_start'))
        assert f'p.{column}=%s' in upcoming.args[0]
        assert upcoming.args[1] == (owner,)
        if role == 'ANTRENOR':
            assert not any('public.abonamente' in q or 'public.plati' in q for q in queries)


def payment_form(**changes):
    return {'id_abonament': '3', 'suma': '100.25', 'data_plata': (datetime.now() - timedelta(minutes=1)).isoformat(timespec='minutes'), 'metoda_plata': 'CARD', 'status_plata': 'EFECTUATA', 'confirm': 'da'} | changes


@pytest.mark.parametrize('change', [{'suma': 'NaN'}, {'suma': '0'}, {'suma': '-1'}, {'suma': '1.001'}, {'suma': '100000000'}, {'id_abonament': 'bad'}, {'metoda_plata': 'X'}, {'status_plata': 'X'}, {'confirm': ''}, {'data_plata': 'bad'}, {'data_plata': '2099-01-01T12:00'}, {'data_plata': '2020-01-01T12:00+02:00'}])
def test_payment_validations_never_write(client, db, api_world, change):
    signed_in(client)
    response = client.post('/api/v1/plati/nou', data=payment_form(**change), headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert not any(c.args[0].startswith('INSERT') for c in db.execute.call_args_list)


def test_payment_records_explicit_amount_after_lock(client, db, api_world):
    signed_in(client)
    response = client.post('/api/v1/plati/nou', data=payment_form(), headers={'X-CSRFToken': token(client)})
    assert response.status_code == 200
    calls = db.execute.call_args_list
    lock = next(i for i, c in enumerate(calls) if 'FOR UPDATE' in c.args[0])
    insert = next(i for i, c in enumerate(calls) if c.args[0].startswith('INSERT INTO public.plati'))
    assert lock < insert
    assert calls[insert].args[1][1] == Decimal('100.25')
    db.commit.assert_called_once()


@pytest.mark.parametrize('condition', ['duplicate', 'subscription'])
def test_duplicate_or_missing_subscription_cannot_create_payment(client, db, api_world, condition):
    signed_in(client)
    api_world[condition] = condition == 'duplicate'
    response = client.post('/api/v1/plati/nou', data=payment_form(), headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert not any(c.args[0].startswith('INSERT') for c in db.execute.call_args_list)


@pytest.mark.parametrize(('condition', 'status'), [
    ('eligible', 201), ('foreign_subscription', 404), ('pending_or_paid', 422),
    ('changed_price', 422),
])
def test_member_simulates_payment_for_own_eligible_subscription(client, db, api_world, condition, status):
    signed_in(client)
    api_world['user'] = user('MEMBRU')
    original = db.execute.side_effect

    def execute(query, params=None):
        result = original(query, params)
        if query.startswith('SELECT id_abonament FROM public.abonamente'):
            result.fetchone.return_value = None if condition == 'foreign_subscription' else {'id_abonament': 3}
        elif query.startswith('SELECT a.id_abonament,t.denumire,t.pret'):
            result.fetchone.return_value = None if condition == 'pending_or_paid' else {'pret': Decimal('150')}
        return result

    db.execute.side_effect = execute
    response = client.post('/api/v1/plati/simulare/3', data={
        'pret_afisat': '100' if condition == 'changed_price' else '150',
        'suma': '1', 'status_plata': 'EFECTUATA', 'id_membru': '99',
    }, headers={'X-CSRFToken': token(client)})

    assert response.status_code == status
    calls = db.execute.call_args_list
    lock = next(call for call in calls if 'FOR UPDATE' in call.args[0])
    assert 'id_membru=%s' in lock.args[0] and lock.args[1] == (3, 7)
    inserts = [call for call in calls if call.args[0].startswith('INSERT')]
    if status == 201:
        assert len(inserts) == 1
        assert "'CARD','IN_ASTEPTARE'" in inserts[0].args[0]
        assert inserts[0].args[1] == (3, Decimal('150'))
        db.commit.assert_called_once()
    else:
        assert not inserts


@pytest.mark.parametrize(('role', 'pending', 'status'), [
    ('ADMIN', True, 200), ('ADMIN', False, 422), ('MEMBRU', True, 403),
])
def test_only_admin_can_confirm_a_pending_payment(client, db, api_world, role, pending, status):
    signed_in(client)
    api_world['user'] = user(role)
    original = db.execute.side_effect

    def execute(query, params=None):
        result = original(query, params)
        if query.startswith('UPDATE public.plati'):
            result.fetchone.return_value = {'id_plata': 9} if pending else None
        return result

    db.execute.side_effect = execute
    response = client.post('/api/v1/plati/9/confirmare', headers={'X-CSRFToken': token(client)})
    assert response.status_code == status
    if role == 'ADMIN':
        query, params = db.execute.call_args.args
        assert "SET status_plata='EFECTUATA'" in query
        assert "AND status_plata='IN_ASTEPTARE'" in query
        assert params == (9,)
    else:
        assert not any(call.args[0].startswith('UPDATE') for call in db.execute.call_args_list)


def test_member_filters_and_pagination_are_sql_parameters(client, db, api_world):
    signed_in(client)
    response = client.get('/api/v1/membri?q=%25_&status=activ&pagina=99999')
    assert response.status_code == 200
    assert response.json['data']['page'] == 1
    query = next(c for c in db.execute.call_args_list if c.args[0].startswith('SELECT m.*'))
    assert 'a.data_start<=CURRENT_DATE' in query.args[0]
    assert 'LIMIT 20 OFFSET %s' in query.args[0]
    assert query.args[1][0] == '%\\%\\_%'
    assert client.get('/api/v1/membri?status=invalid').status_code == 400


def test_history_scopes_every_query(client, db, api_world):
    signed_in(client)
    response = client.get('/api/v1/membri/7/istoric')
    assert response.status_code == 200
    assert response.json['data']['member']['data_inscriere'] == '2026-01-01'
    history = [c for c in db.execute.call_args_list if 'WHERE' in c.args[0] and not c.args[0].startswith('SELECT u.*')]
    assert len(history) == 5
    assert all(c.args[1] == (7,) for c in history)


def test_trainer_specializations_cannot_be_modified_or_read_for_another_owner(client, db, api_world):
    signed_in(client)
    api_world['user'] = user('ANTRENOR')
    assert client.get('/api/v1/antrenori/9/specializari').status_code == 404
    assert client.get('/api/v1/antrenori/8/specializari').status_code == 200
    response = client.post('/api/v1/antrenori/8/specializari', headers={'X-CSRFToken': token(client)})
    assert response.status_code == 403
    assert not any(c.args[0].startswith(('DELETE', 'INSERT')) for c in db.execute.call_args_list)


def test_api_database_error_is_json_without_sql(client, db, api_world):
    signed_in(client)
    original = db.execute.side_effect
    def execute(query, params=None):
        if 'FROM public.plati p' in query:
            raise psycopg.OperationalError('secret-personal-data')
        return original(query, params)
    db.execute.side_effect = execute
    response = client.get('/api/v1/plati')
    assert response.status_code == 503
    assert response.is_json
    assert 'secret-personal-data' not in response.text


def test_api_validation_does_not_return_html_or_passwords(client, api_world):
    signed_in(client)
    response = client.post('/api/v1/conturi/nou/MEMBRU', data={'password': 'secret', 'password_confirm': 'secret'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert 'secret' not in response.text
    assert '<html' not in response.text

@pytest.mark.parametrize('role', ['MEMBRU', 'ANTRENOR'])
@pytest.mark.parametrize('path', ['/membri/nou', '/antrenori/nou', '/clase/nou', '/plati/nou', '/conturi/nou/MEMBRU', '/abonamente/3/status', '/antrenori/specializari/nou'])
def test_admin_writes_cannot_be_triggered_by_other_roles(client, db, api_world, role, path):
    signed_in(client)
    api_world['user'] = user(role)
    response = client.post('/api/v1' + path, data={'status': 'ANULAT'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 403
    assert not any(c.args[0].startswith(('INSERT', 'UPDATE', 'DELETE')) for c in db.execute.call_args_list)


def test_resume_subscription_checks_overlap_before_update(client, db, api_world):
    signed_in(client)
    original = db.execute.side_effect
    def execute(query, params=None):
        out = original(query, params)
        if query.startswith('SELECT id_membru FROM public.abonamente'):
            out.fetchone.return_value = {'id_membru': 7}
        elif query.startswith('SELECT * FROM public.abonamente'):
            out.fetchone.return_value = {'status': 'SUSPENDAT', 'data_start': date.today(), 'data_sfarsit': date.today() + timedelta(days=10)}
        elif query.startswith('SELECT id_abonament FROM public.abonamente'):
            out.fetchone.return_value = {'id_abonament': 4}
        return out
    db.execute.side_effect = execute
    response = client.post('/api/v1/abonamente/3/status', data={'status': 'ACTIV'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert 'suprapune' in response.json['messages'][0]['text']
    assert not any(c.args[0].startswith('UPDATE') for c in db.execute.call_args_list)


def test_suspend_subscription_locks_member_before_subscription(client, db, api_world):
    signed_in(client)
    original = db.execute.side_effect
    def execute(query, params=None):
        out = original(query, params)
        if query.startswith('SELECT id_membru FROM public.abonamente'):
            out.fetchone.return_value = {'id_membru': 7}
        elif query.startswith('SELECT * FROM public.abonamente'):
            out.fetchone.return_value = {'status': 'ACTIV', 'data_start': date.today(), 'data_sfarsit': date.today() + timedelta(days=10)}
        return out
    db.execute.side_effect = execute
    response = client.post('/api/v1/abonamente/3/status', data={'status': 'SUSPENDAT'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 200
    locks = [c for c in db.execute.call_args_list if 'FOR UPDATE' in c.args[0]]
    assert 'public.membri' in locks[0].args[0]
    assert 'public.abonamente' in locks[1].args[0]
    update = next(c for c in db.execute.call_args_list if c.args[0].startswith('UPDATE'))
    assert update.args[1] == ('SUSPENDAT', 3, 7)


@pytest.mark.parametrize('status', ['ANULAT', 'EXPIRAT'])
def test_closed_subscription_cannot_be_reopened(client, db, api_world, status):
    signed_in(client)
    original = db.execute.side_effect
    def execute(query, params=None):
        out = original(query, params)
        if query.startswith('SELECT id_membru FROM public.abonamente'):
            out.fetchone.return_value = {'id_membru': 7}
        elif query.startswith('SELECT * FROM public.abonamente'):
            out.fetchone.return_value = {'status': status, 'data_sfarsit': date.today() + timedelta(days=10)}
        return out
    db.execute.side_effect = execute
    response = client.post('/api/v1/abonamente/3/status', data={'status': 'ACTIV'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert not any(c.args[0].startswith('UPDATE') for c in db.execute.call_args_list)


def test_specialization_selection_validates_before_replacing(client, db, api_world):
    signed_in(client)
    response = client.post('/api/v1/antrenori/8/specializari', data={'specializari': ['999']}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert not any(c.args[0].startswith('DELETE') for c in db.execute.call_args_list)


def test_specialization_creation_validates_length_and_handles_duplicate(client, db, api_world):
    from psycopg.errors import UniqueViolation
    signed_in(client)
    response = client.post('/api/v1/antrenori/specializari/nou', data={'denumire': ''}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    original = db.execute.side_effect
    def execute(query, params=None):
        if query.startswith('INSERT INTO public.specializari'):
            raise UniqueViolation('private SQL')
        return original(query, params)
    db.execute.side_effect = execute
    response = client.post('/api/v1/antrenori/specializari/nou', data={'denumire': 'Yoga'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert 'private SQL' not in response.text


# Refolosește simularea regulilor de capacitate și disponibilitate din suita existentă.
from test_role_interfaces import world


def test_api_booking_keeps_member_owner_and_capacity_rules(client, db, world):
    signed_in(client)
    world['role'] = 'MEMBRU'
    world['full'] = True
    response = client.post('/api/v1/clase/10/rezervare', data={'id_membru': '999'}, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 422
    assert not any(c.args[0].startswith('INSERT INTO public.rezervari_clase') for c in db.execute.call_args_list)
    member_lock = next(c for c in db.execute.call_args_list if 'public.membri WHERE id_membru=%s FOR UPDATE' in c.args[0])
    assert member_lock.args[1] == (7,)


def test_api_booking_cannot_bypass_csrf(client, db, world):
    signed_in(client)
    world['role'] = 'MEMBRU'
    assert client.post('/api/v1/clase/10/rezervare').status_code == 400
    assert not any(c.args[0].startswith('INSERT') for c in db.execute.call_args_list)


def test_api_revokes_deactivated_session(client, api_world):
    signed_in(client)
    api_world['user'] = None
    assert client.get('/api/v1/dashboard').status_code == 401
    assert client.get('/api/v1/session').json['data']['user'] is None
    with client.session_transaction() as current:
        assert 'user_id' not in current


def test_api_trainer_appointment_ignores_forged_trainer_id(client, db, world):
    signed_in(client)
    world['role'] = 'ANTRENOR'
    response = client.post('/api/v1/programari/nou', data={
        'id_membru': '7', 'id_antrenor': '999',
        'data_ora_start': (datetime.now() + timedelta(days=3)).isoformat(timespec='minutes'),
        'durata_minute': '60', 'observatii': '',
    }, headers={'X-CSRFToken': token(client)})
    assert response.status_code == 200
    insert = next(c for c in db.execute.call_args_list if c.args[0].startswith('INSERT INTO public.programari_personale'))
    assert insert.args[1][:2] == (7, 8)
