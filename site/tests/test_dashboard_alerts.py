from datetime import date, timedelta
from unittest.mock import Mock

import pytest

from test_app import signed_in, user


@pytest.fixture
def dashboard_data(db):
    state = {'role': 'MEMBRU', 'active': True, 'alerts': []}

    def execute(query, params=None):
        result = Mock()
        result.fetchall.return_value = []
        result.fetchone.return_value = {}
        if query.startswith('SELECT u.*, r.denumire'):
            result.fetchone.return_value = user(state['role']) if state['active'] else None
        elif 'AS zile_ramase' in query:
            result.fetchall.return_value = state['alerts']
        return result

    db.execute.side_effect = execute
    return state


@pytest.mark.parametrize('role', ['ADMIN', 'MEMBRU'])
def test_expiry_alerts_are_visible_and_scoped(client, db, dashboard_data, role):
    dashboard_data.update(role=role, alerts=[{
        'id_abonament': 1, 'denumire': 'Lunar', 'nume': 'NumePrivat',
        'prenume': 'PrenumePrivat', 'data_sfarsit': date.today() + timedelta(days=1),
        'zile_ramase': 1,
    }])
    signed_in(client)
    response = client.get('/?id_membru=999&rol=ADMIN')
    assert response.status_code == 200
    assert 'Expiră mâine' in response.text
    assert ('NumePrivat' in response.text) == (role == 'ADMIN')
    query = next(c for c in db.execute.call_args_list if 'AS zile_ramase' in c.args[0])
    assert "a.status='ACTIV'" in query.args[0]
    assert 'a.data_start<=CURRENT_DATE' in query.args[0]
    assert 'a.data_sfarsit>CURRENT_DATE' in query.args[0]
    assert 'a.data_sfarsit<=CURRENT_DATE+7' in query.args[0]
    if role == 'MEMBRU':
        assert 'AND a.id_membru=%s' in query.args[0]
        assert query.args[1] == (7,)
    else:
        assert query.args[1] == ()
    assert not any(c.args[0].startswith(('INSERT', 'UPDATE', 'DELETE')) for c in db.execute.call_args_list)


def test_trainer_never_queries_subscription_alerts(client, db, dashboard_data):
    dashboard_data['role'] = 'ANTRENOR'
    signed_in(client)
    response = client.get('/')
    assert response.status_code == 200
    assert 'expiry-heading' not in response.text
    assert not any('public.abonamente' in c.args[0] for c in db.execute.call_args_list)


def test_empty_expiry_state(client, dashboard_data):
    signed_in(client)
    assert 'Nu există abonamente active care expiră' in client.get('/').text


def test_dashboard_rejects_anonymous(client):
    response = client.get('/')
    assert response.status_code == 302
    assert '/autentificare' in response.location


def test_disabled_account_loses_dashboard_access(client, db, dashboard_data):
    signed_in(client)
    dashboard_data['active'] = False
    assert client.get('/').status_code == 302
    assert len(db.execute.call_args_list) == 1
    with client.session_transaction() as session:
        assert 'user_id' not in session


@pytest.mark.parametrize('role', ['MEMBRU', 'ANTRENOR'])
def test_session_role_cannot_grant_admin_access(client, db, dashboard_data, role):
    dashboard_data['role'] = role
    signed_in(client)
    with client.session_transaction() as session:
        session['role'] = session['rol'] = 'ADMIN'
    assert client.get('/rapoarte/plati.csv').status_code == 403
    assert len(db.execute.call_args_list) == 1
