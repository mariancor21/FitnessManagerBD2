import re
from datetime import date
from unittest.mock import Mock

import psycopg
import pytest
from werkzeug.security import check_password_hash, generate_password_hash

from fitness_manager import auth, commands, views


def user(role='ADMIN', **changes):
    row = dict(id_utilizator=1, username='test_admin', email='admin@example.com',
               parola_hash=generate_password_hash('test-password-123'), activ=True, rol=role,
               id_membru=7 if role == 'MEMBRU' else None,
               id_antrenor=8 if role == 'ANTRENOR' else None)
    row.update(changes)
    return row


def csrf(client, url='/autentificare'):
    response = client.get(url)
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.text)
    assert match, response.text
    return match.group(1)


def signed_in(client):
    with client.session_transaction() as session:
        session['user_id'] = 1


def test_login_get_never_connects(client, monkeypatch):
    monkeypatch.setattr(auth, 'get_db', lambda: pytest.fail('Conexiune neașteptată'))
    response = client.get('/autentificare')
    assert response.status_code == 200
    assert 'Intră în cont' in response.text
    assert response.headers['Cache-Control'] == 'no-store'


@pytest.mark.parametrize('path', ['/', '/membri', '/membri/nou', '/membri/1/editare', '/membri/1/stergere'])
def test_anonymous_redirect(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response.location.endswith('/autentificare')


def test_missing_csrf_rejected(client):
    assert client.post('/autentificare', data={'username': 'x', 'password': 'y'}).status_code == 400


@pytest.mark.parametrize('changes', [{}, {'activ': False}, {'rol': 'DEMO_BD2_MEMBRU'},
                                   {'parola_hash': '!CONT_DE_TEST_DEZACTIVAT!'},
                                   {'rol': 'MEMBRU', 'id_membru': None}])
def test_login_accepts_only_valid_active_accounts(client, db, changes):
    db.execute.return_value.fetchone.return_value = user(**changes)
    response = client.post('/autentificare', data={'csrf_token': csrf(client),
                           'username': 'test_admin', 'password': 'test-password-123'})
    assert response.status_code == (302 if not changes else 200)
    with client.session_transaction() as session:
        assert ('user_id' in session) == (not changes)


@pytest.mark.parametrize('role', ['ANTRENOR', 'MEMBRU'])
@pytest.mark.parametrize('path', ['/membri', '/membri/nou', '/membri/1/editare', '/membri/1/stergere'])
def test_role_denies_member_pages(client, db, role, path):
    signed_in(client)
    db.execute.return_value.fetchone.return_value = user(role)
    assert client.get(path).status_code == 403
    # Și POST este verificat pe server.
    token = csrf(client, '/')
    assert client.post(path, data={'csrf_token': token}).status_code in (403, 405)


def test_deactivated_session_is_revoked(client, db):
    signed_in(client)
    db.execute.return_value.fetchone.return_value = None
    assert client.get('/membri').status_code == 302
    with client.session_transaction() as session:
        assert 'user_id' not in session


@pytest.mark.parametrize('role', ['ADMIN', 'MEMBRU', 'ANTRENOR'])
def test_dashboard_queries_are_scoped(client, db, role):
    signed_in(client)
    account = user(role)
    stats = {'membri': 0} if role == 'ADMIN' else {'programari': 0}
    db.execute.return_value.fetchall.return_value = []
    db.execute.return_value.fetchone.side_effect = [account, stats]
    assert client.get('/').status_code == 200
    if role != 'ADMIN':
        query, params = db.execute.call_args_list[1].args
        profile_id = account['id_membru'] if role == 'MEMBRU' else account['id_antrenor']
        assert set(params) == {profile_id}
        assert ('id_membru=%s' if role == 'MEMBRU' else 'id_antrenor=%s') in query


def test_search_is_parameterized_and_html_escaped(client, db):
    signed_in(client)
    db.execute.return_value.fetchone.side_effect = [user(), {'n': 1}]
    db.execute.return_value.fetchall.return_value = [dict(id_membru=1, nume='<script>bad()</script>',
        prenume='Test', email='x@example.com', telefon=None, data_nasterii=None, data_inscriere=date.today())]
    response = client.get('/membri', query_string={'q': "' OR 1=1 --"})
    assert response.status_code == 200
    assert '<script>bad()</script>' not in response.text
    assert '&lt;script&gt;' in response.text
    for call in db.execute.call_args_list[1:]:
        assert "' OR 1=1 --" not in call.args[0]
        assert call.args[1][0] == "%' OR 1=1 --%"


def test_member_validation():
    values, errors = views.member_values(dict(nume='A', prenume='B', email='a@b.com', telefon='',
        data_nasterii='', data_inscriere='2020-01-01'))
    assert not errors and values['telefon'] is None and values['data_nasterii'] is None
    for changes in ({'nume': ''}, {'email': 'invalid'}, {'data_inscriere': 'tomorrow'},
                    {'data_nasterii': '2999-01-01'}, {'telefon': '1' * 21},
                    {'data_nasterii': '2021-01-01'}):
        assert views.member_values(dict(nume='A', prenume='B', email='a@b.com', telefon='',
            data_nasterii='', data_inscriere='2020-01-01') | changes)[1]


@pytest.mark.parametrize('edit', [False, True])
def test_member_save(client, db, edit):
    signed_in(client)
    account = user()
    db.execute.return_value.fetchone.return_value = account
    token = csrf(client, '/')
    db.execute.reset_mock()
    db.execute.return_value.fetchone.side_effect = [account, {'id_membru': 7}] if edit else [account]
    url = '/membri/7/editare' if edit else '/membri/nou'
    response = client.post(url, data={'csrf_token': token, 'nume': 'Test', 'prenume': 'Membru',
        'email': 'test@example.com', 'telefon': '', 'data_nasterii': '', 'data_inscriere': '2020-01-01'})
    assert response.status_code == 302
    assert ('UPDATE public.membri' if edit else 'INSERT INTO public.membri') in db.execute.call_args.args[0]
    db.commit.assert_called_once()


@pytest.mark.parametrize('error', [None, psycopg.errors.ForeignKeyViolation])
def test_delete_preserves_related_records(client, db, error):
    signed_in(client)
    account = user()
    member = dict(id_membru=7, nume='Test', prenume='Membru', email='test@example.com')
    db.execute.return_value.fetchone.return_value = account
    token = csrf(client, '/')
    db.execute.reset_mock()
    def execute(query, params):
        if 'DELETE' in query and error:
            raise error()
        result = Mock()
        result.fetchone.return_value = account if 'utilizatori' in query else member
        return result
    db.execute.side_effect = execute
    assert client.post('/membri/7/stergere', data={'csrf_token': token}).status_code == 302
    if error:
        db.rollback.assert_called_once()
        db.commit.assert_not_called()
    else:
        db.commit.assert_called_once()
    assert all('CASCADE' not in c.args[0] for c in db.execute.call_args_list)


def test_duplicate_email_rolls_back(client, db):
    signed_in(client)
    db.execute.return_value.fetchone.return_value = user()
    token = csrf(client, '/')
    original = db.execute.return_value
    def execute(query, params):
        if 'INSERT INTO public.membri' in query:
            raise psycopg.errors.UniqueViolation()
        return original
    db.execute.side_effect = execute
    response = client.post('/membri/nou', data={'csrf_token': token, 'nume': 'A', 'prenume': 'B',
        'email': 'duplicate@example.com', 'data_inscriere': '2020-01-01'})
    assert response.status_code == 200
    assert 'Există deja un membru' in response.text
    db.rollback.assert_called_once()


def test_database_error_is_generic(client, db):
    db.execute.side_effect = psycopg.OperationalError('private connection details')
    signed_in(client)
    response = client.get('/')
    assert response.status_code == 503
    assert 'private connection details' not in response.text


@pytest.mark.parametrize('path', ['/membri/nou', '/membri/7/editare', '/membri/7/stergere'])
def test_admin_form_pages_render(client, db, path):
    signed_in(client)
    member = dict(id_membru=7, nume='Test', prenume='Membru', email='test@example.com',
                  telefon=None, data_nasterii=None, data_inscriere=date.today())
    db.execute.return_value.fetchone.side_effect = [user(), member]
    response = client.get(path)
    assert response.status_code == 200
    assert 'name="csrf_token"' in response.text


def test_logout_clears_session(client, db):
    signed_in(client)
    db.execute.return_value.fetchone.return_value = user('MEMBRU')
    token = csrf(client, '/')
    assert client.get('/deconectare').status_code == 405
    assert client.post('/deconectare', data={'csrf_token': token}).status_code == 302
    with client.session_transaction() as session:
        assert 'user_id' not in session


def test_create_account_explicit_and_hashed(app, db):
    result = app.test_cli_runner().invoke(args=['create-user', '--username', 'new_admin',
        '--email', 'new@example.com', '--role', 'ADMIN'],
        input='test-password-123\ntest-password-123\ny\n')
    assert result.exit_code == 0, result.output
    params = db.execute.call_args.args[1]
    assert params[2].startswith('scrypt:')
    assert check_password_hash(params[2], 'test-password-123')
    db.commit.assert_called_once()


def test_create_account_cancel_does_not_write(app, db):
    result = app.test_cli_runner().invoke(args=['create-user', '--username', 'new_admin',
        '--email', 'new@example.com', '--role', 'ADMIN'],
        input='test-password-123\ntest-password-123\nn\n')
    assert result.exit_code != 0
    db.execute.assert_not_called()
