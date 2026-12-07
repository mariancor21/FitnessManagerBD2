from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest

from test_app import csrf, signed_in, user
from test_role_interfaces import world


@pytest.fixture
def calendar_data(db):
    state = {'role': 'MEMBRU', 'reserved': False, 'full': False}

    def execute(query, params=None):
        result = Mock()
        result.fetchone.return_value = None
        result.fetchall.return_value = []
        if query.startswith('SELECT u.*, r.denumire'):
            result.fetchone.return_value = user(state['role'])
        elif 'FROM public.clase_fitness c WHERE' in query:
            result.fetchall.return_value = [dict(id_clasa=10, denumire='<script>Test</script>',
                data_ora_start=datetime(2027, 2, 15, 10), durata_minute=60,
                capacitate=10, inscrisi=10 if state['full'] else 2, rezervata=state['reserved'])]
        elif 'SELECT p.id_programare,p.data_ora_start' in query:
            result.fetchall.return_value = [dict(id_programare=20,
                data_ora_start=datetime(2027, 2, 15, 12), durata_minute=60)]
        return result

    db.execute.side_effect = execute
    return state


def test_calendar_requires_login(client):
    assert client.get('/calendar').status_code == 302


@pytest.mark.parametrize('role', ['ADMIN', 'ANTRENOR', 'MEMBRU'])
def test_calendar_is_scoped_to_real_role(client, db, calendar_data, role):
    calendar_data['role'] = role
    signed_in(client)
    response = client.get('/calendar?luna=2027-02-01&zi=2027-02-15&id_membru=999&id_antrenor=999')
    assert response.status_code == 200
    assert 'Februarie 2027' in response.text
    assert '12:00' in response.text
    assert '&lt;script&gt;Test&lt;/script&gt;' in response.text
    assert '<script>Test</script>' not in response.text
    calls = db.execute.call_args_list
    classes = next(c for c in calls if 'FROM public.clase_fitness c WHERE' in c.args[0])
    appointments = next(c for c in calls if 'SELECT p.id_programare,p.data_ora_start' in c.args[0])
    assert "p.status='PROGRAMATA'" in appointments.args[0]
    assert 'LIMIT' not in classes.args[0]  # Nu ascundem evenimente în intervalul selectat.
    if role == 'MEMBRU':
        assert 'mine.id_membru=%s' in classes.args[0]
        assert classes.args[1][0] == 7
        assert 'p.id_membru=%s' in appointments.args[0]
        assert appointments.args[1][-1] == 7
    elif role == 'ANTRENOR':
        assert 'c.id_antrenor=%s' in classes.args[0]
        assert classes.args[1][-1] == 8
        assert 'p.id_antrenor=%s' in appointments.args[0]
        assert appointments.args[1][-1] == 8
    assert not any(c.args[0].startswith(('INSERT', 'UPDATE', 'DELETE')) for c in calls)


@pytest.mark.parametrize('query', ['luna=bad', 'luna=9999-12-01',
    'luna=2027-02-01&zi=2027-03-01', 'luna=2027-02-01&zi=bad'])
def test_calendar_rejects_invalid_dates_before_reading_events(client, db, calendar_data, query):
    signed_in(client)
    assert client.get('/calendar?' + query).status_code == 400
    assert len(db.execute.call_args_list) == 1


@pytest.mark.parametrize('reserved,full,label', [(True, False, 'Rezervarea ta este confirmată'),
    (False, True, 'Clasă completă'), (False, False, 'Rezervă locul')])
def test_calendar_reservation_state(client, calendar_data, reserved, full, label):
    calendar_data.update(reserved=reserved, full=full)
    signed_in(client)
    assert label in client.get('/calendar?luna=2027-02-01&zi=2027-02-15').text


def test_calendar_prefills_appointment_date(client, world):
    signed_in(client)
    assert '2027-02-15T09:00' in client.get('/programari/nou?zi=2027-02-15').text
    assert client.get('/programari/nou?zi=bad').status_code == 400


def test_trainer_creates_only_for_self_even_with_forged_trainer(client, db, world):
    token = csrf(client)
    world['role'] = 'ANTRENOR'
    signed_in(client)
    response = client.post('/programari/nou', data=dict(csrf_token=token,
        id_membru=7, id_antrenor=999, data_ora_start=world['future'].isoformat(), durata_minute=60))
    assert response.status_code == 302
    insert = next(c for c in db.execute.call_args_list if c.args[0].startswith('INSERT INTO public.programari_personale'))
    assert insert.args[1][:2] == (7, 8)
    db.commit.assert_called_once()


def test_trainer_cannot_create_conflicting_session(client, db, world):
    token = csrf(client)
    world.update(role='ANTRENOR', conflict=True)
    signed_in(client)
    response = client.post('/programari/nou', data=dict(csrf_token=token,
        id_membru=7, id_antrenor=8, data_ora_start=world['future'].isoformat(), durata_minute=60))
    assert response.status_code == 200
    assert not any(c.args[0].startswith('INSERT') for c in db.execute.call_args_list)
    db.rollback.assert_called_once()
