from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import Mock

import psycopg
import pytest
from werkzeug.security import check_password_hash

from fitness_manager.subscriptions import plan_values
from test_app import csrf, signed_in, user


def setup_db(db, role='ADMIN', *, linked=False, duplicate=False,
             overlap=False, missing_plan=False, missing_member=False):
    account = user(role)
    def execute(query, params=None):
        result = Mock()
        result.fetchone.return_value = None
        result.fetchall.return_value = []
        if 'r.denumire AS rol FROM public.utilizatori u' in query:
            result.fetchone.return_value = account
        elif 'FOR UPDATE' in query:
            result.fetchone.return_value = None if missing_member else {'id': 7, 'id_membru': 7}
        elif query.startswith('SELECT id_utilizator FROM public.utilizatori'):
            result.fetchone.return_value = {'id_utilizator': 9} if linked else None
        elif query.startswith(('INSERT INTO public.membri', 'INSERT INTO public.antrenori')):
            result.fetchone.return_value = {'id': 7}
        elif query.startswith('INSERT INTO public.utilizatori') and duplicate:
            raise psycopg.errors.UniqueViolation()
        elif query.startswith('INSERT INTO public.utilizatori'):
            result.fetchone.return_value = {'id_utilizator': 19}
        elif 'FROM public.tipuri_abonamente WHERE id_tip=' in query:
            result.fetchone.return_value = None if missing_plan else {'id_tip': 3, 'durata_zile': 30}
        elif query.startswith('SELECT id_abonament'):
            result.fetchone.return_value = {'id_abonament': 1} if overlap else None
        elif 'AS programari' in query or 'AS membri' in query:
            result.fetchone.return_value = {'programari': 0}
        return result
    db.execute.side_effect = execute


def write_queries(db):
    return [c for c in db.execute.call_args_list if c.args[0].lstrip().startswith(('INSERT', 'UPDATE', 'DELETE'))]


@pytest.mark.parametrize('path', ['/conturi', '/conturi/nou/MEMBRU', '/abonamente', '/abonamente/tipuri/nou'])
def test_new_pages_require_login(client, path):
    assert client.get(path).status_code == 302


@pytest.mark.parametrize('role', ['MEMBRU', 'ANTRENOR'])
@pytest.mark.parametrize('path', ['/conturi', '/conturi/nou/MEMBRU', '/conturi/nou/ANTRENOR', '/abonamente/tipuri/nou'])
def test_account_management_and_catalog_admin_only(client, db, role, path):
    signed_in(client)
    setup_db(db, role)
    assert client.get(path).status_code == 403
    token = csrf(client, '/')
    if path != '/conturi':
        assert client.post(path, data={'csrf_token': token}).status_code == 403
    assert not write_queries(db)


@pytest.mark.parametrize('path', ['/conturi', '/conturi/nou/MEMBRU', '/conturi/nou/ANTRENOR', '/abonamente/tipuri/nou'])
def test_admin_new_pages_render(client, db, path):
    signed_in(client)
    setup_db(db)
    assert client.get(path).status_code == 200


def account_form(token, **changes):
    return dict(csrf_token=token, username='new_user', email='new@example.com',
                password='a-new-test-password', password_confirm='a-new-test-password',
                profile_id='', nume='Exemplu', prenume='Test', telefon='') | changes


@pytest.mark.parametrize('role', ['MEMBRU', 'ANTRENOR'])
@pytest.mark.parametrize('existing', [False, True])
def test_create_account_with_correct_profile(client, db, role, existing):
    signed_in(client)
    setup_db(db)
    path = '/conturi/nou/' + role
    token = csrf(client, path)
    response = client.post(path, data=account_form(token, profile_id='7' if existing else ''))
    assert response.status_code == 302
    inserts = write_queries(db)
    profile_inserts = [c for c in inserts if c.args[0].startswith(('INSERT INTO public.membri', 'INSERT INTO public.antrenori'))]
    assert len(profile_inserts) == (0 if existing else 1)
    if not existing:
        assert ('public.membri' if role == 'MEMBRU' else 'public.antrenori') in profile_inserts[0].args[0]
    account_insert = next(c for c in inserts if 'INSERT INTO public.utilizatori' in c.args[0])
    params = account_insert.args[1]
    assert params[3:] == ((7, None, True, False, role) if role == 'MEMBRU' else (None, 7, True, False, role))
    assert params[2].startswith('scrypt:')
    assert check_password_hash(params[2], 'a-new-test-password')
    db.commit.assert_called_once()


def test_existing_inactive_account_not_reused(client, db):
    signed_in(client)
    setup_db(db, linked=True)
    path = '/conturi/nou/MEMBRU'
    response = client.post(path, data=account_form(csrf(client, path), profile_id='7'))
    assert response.status_code == 200
    assert 'Profilul are deja un cont' in response.text
    assert 'a-new-test-password' not in response.text
    assert not write_queries(db)
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_account_duplicate_rolls_back_profile_and_account(client, db):
    signed_in(client)
    setup_db(db, duplicate=True)
    path = '/conturi/nou/ANTRENOR'
    response = client.post(path, data=account_form(csrf(client, path)))
    assert response.status_code == 200
    assert 'Nu a fost creat niciun cont sau profil nou' in response.text
    assert 'a-new-test-password' not in response.text
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.mark.parametrize('changes', [{'password_confirm': 'different'}, {'password': 'short'},
                                   {'email': 'invalid'}, {'profile_id': '-1'},
                                   {'profile_id': '99999999999'}, {'nume': ''}])
def test_invalid_account_form(client, db, changes):
    signed_in(client)
    setup_db(db)
    path = '/conturi/nou/MEMBRU'
    response = client.post(path, data=account_form(csrf(client, path), **changes))
    assert response.status_code == 200
    assert not write_queries(db)


def test_cannot_create_admin_via_web(client, db):
    signed_in(client)
    setup_db(db)
    assert client.get('/conturi/nou/ADMIN').status_code == 404


def test_trainer_cannot_choose_subscriptions(client, db):
    signed_in(client)
    setup_db(db, 'ANTRENOR')
    token = csrf(client, '/')
    assert client.get('/abonamente').status_code == 403
    assert client.post('/abonamente/alegere', data={'csrf_token': token}).status_code == 403
    assert not write_queries(db)


@pytest.mark.parametrize('role', ['ADMIN', 'MEMBRU'])
def test_catalog_and_history_render(client, db, role):
    signed_in(client)
    account = user(role)
    def execute(query, params=None):
        result = Mock()
        result.fetchone.return_value = account
        result.fetchall.return_value = []
        if query.startswith('SELECT * FROM public.tipuri_abonamente'):
            result.fetchall.return_value = [dict(id_tip=3, denumire='Lunar', durata_zile=30,
                pret=Decimal('180.50'), descriere='<script>bad()</script>')]
        elif 'AS status_afisat' in query:
            result.fetchall.return_value = [dict(id_abonament=1, denumire='Lunar', nume='Exemplu',
                prenume='Test', data_start=date.today(), data_sfarsit=date.today()+timedelta(days=30), status_afisat='ACTIV')]
        return result
    db.execute.side_effect = execute
    response = client.get('/abonamente')
    assert response.status_code == 200
    assert '180.50' in response.text
    assert '<script>bad()</script>' not in response.text
    if role == 'MEMBRU':
        history = next(c for c in db.execute.call_args_list if 'AS status_afisat' in c.args[0])
        assert 'WHERE a.id_membru=%s' in history.args[0]
        assert history.args[1] == (7,)
        assert 'name="id_membru"' not in response.text


def selection(token, **changes):
    return dict(csrf_token=token, id_tip='3', id_membru='19',
                data_start=date.today().isoformat(), confirm='da') | changes


@pytest.mark.parametrize('role', ['ADMIN', 'MEMBRU'])
def test_subscription_uses_server_duration_and_member_identity(client, db, role):
    signed_in(client)
    setup_db(db, role)
    token = csrf(client, '/abonamente')
    response = client.post('/abonamente/alegere', data=selection(token, durata_zile='9999', pret='0.01'))
    assert response.status_code == 302
    insert = write_queries(db)[0]
    assert 'INSERT INTO public.abonamente' in insert.args[0]
    assert insert.args[1] == (7 if role == 'MEMBRU' else 19, 3, date.today(), date.today()+timedelta(days=30))
    assert len(write_queries(db)) == 1  # Nu se creează o plată fictivă.
    assert any('FOR UPDATE' in c.args[0] for c in db.execute.call_args_list)
    db.commit.assert_called_once()


@pytest.mark.parametrize('problem', ['overlap', 'missing_plan', 'missing_member'])
def test_subscription_rejects_conflicts(client, db, problem):
    signed_in(client)
    setup_db(db, **{problem: True})
    token = csrf(client, '/abonamente')
    response = client.post('/abonamente/alegere', data=selection(token))
    assert response.status_code == 302
    assert not write_queries(db)
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.mark.parametrize('changes', [{'confirm': ''}, {'data_start': '2020-01-01'},
    {'data_start': 'bad'}, {'id_tip': 'bad'}, {'id_tip': '99999999999'}, {'id_membru': ''}])
def test_invalid_subscription_selection_does_not_write(client, db, changes):
    signed_in(client)
    setup_db(db)
    token = csrf(client, '/abonamente')
    assert client.post('/abonamente/alegere', data=selection(token, **changes)).status_code == 302
    assert not write_queries(db)


@pytest.mark.parametrize('path', ['/conturi/nou/MEMBRU', '/abonamente/alegere', '/abonamente/tipuri/nou'])
def test_new_forms_require_csrf(client, db, path):
    signed_in(client)
    setup_db(db)
    assert client.post(path, data={}).status_code == 400
    assert not write_queries(db)


@pytest.mark.parametrize('price', ['-1', 'NaN', 'Infinity', '1.234', '100000000'])
def test_catalog_rejects_invalid_price(price):
    assert plan_values(dict(denumire='Lunar', durata_zile='30', pret=price))[3]


def test_create_catalog_type(client, db):
    signed_in(client)
    setup_db(db)
    path = '/abonamente/tipuri/nou'
    response = client.post(path, data={'csrf_token': csrf(client, path),
        'denumire': 'Lunar', 'durata_zile': '30', 'pret': '180,50', 'descriere': 'Acces sală'})
    assert response.status_code == 302
    insert = write_queries(db)[0]
    assert insert.args[1] == ('Lunar', 30, Decimal('180.50'), 'Acces sală')
    db.commit.assert_called_once()


def test_duplicate_catalog_type_is_reported(client, db):
    signed_in(client)
    setup_db(db)
    path = '/abonamente/tipuri/nou'
    token = csrf(client, path)
    original_execute = db.execute.side_effect
    def execute(query, params=None):
        if query.startswith('INSERT INTO public.tipuri_abonamente'):
            raise psycopg.errors.UniqueViolation()
        return original_execute(query, params)
    db.execute.side_effect = execute
    response = client.post(path, data={'csrf_token': token,
        'denumire': 'Lunar', 'durata_zile': '30', 'pret': '180.50'})
    assert response.status_code == 200
    assert 'Există deja un tip de abonament' in response.text
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.mark.parametrize('duration', ['0', '-1', '3651', '1.5', 'invalid'])
def test_catalog_rejects_invalid_duration(duration):
    assert plan_values(dict(denumire='Lunar', durata_zile=duration, pret='180'))[3]
