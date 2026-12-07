"""Acces pe roluri, izolarea rândurilor și reguli tranzacționale ale noilor interfețe."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import psycopg
import pytest

from fitness_manager.activities import event_values
from test_app import csrf, signed_in, user


@pytest.fixture
def world(db):
    state = dict(role='ADMIN', full=False, duplicate=False, foreign=False,
                 conflict=False, past=False, finished=False, related=False, booked=0)
    future = datetime.now().replace(second=0,microsecond=0) + timedelta(days=3)
    trainer = dict(id_antrenor=8,nume='Antrenor',prenume='Propriu',email='trainer@example.com',
                   telefon=None,data_angajare=date(2020,1,1),salariu=Decimal('5000.00'))
    member = dict(id_membru=7,nume='Membru',prenume='Propriu',email='member@example.com')
    payment = dict(id_plata=1,nume='Membru',prenume='Propriu',denumire='Lunar',
                   suma=Decimal('180.00'),data_plata=future,metoda_plata='CARD',status_plata='EFECTUATA')
    def execute(query, params=None):
        out = Mock()
        out.fetchone.return_value = None
        out.fetchall.return_value = []
        out.fetchmany.return_value = []
        event = dict(id_clasa=10,id_antrenor=8,denumire='Clasa mea',data_ora_start=future,
                     durata_minute=60,capacitate=1 if state['full'] else 10,descriere='Mobilitate',
                     antrenor_nume='Antrenor',antrenor_prenume='Propriu',inscrisi=1)
        appointment = dict(id_programare=20,id_antrenor=8,id_membru=7,data_ora_start=future,
                           durata_minute=60,status='FINALIZATA' if state['finished'] else 'PROGRAMATA',
                           observatii='Test',membru_nume='Membru',membru_prenume='Propriu',
                           antrenor_nume='Antrenor',antrenor_prenume='Propriu',viitoare=True)
        if state['past']:
            event['data_ora_start'] = future - timedelta(days=5)
            appointment['data_ora_start'] = future - timedelta(days=5)
        if query.startswith('SELECT u.*, r.denumire'):
            out.fetchone.return_value = user(state['role'])
        elif query.startswith('SELECT u.id_utilizator,u.username'):
            out.fetchone.return_value = user('MEMBRU')
        elif query.startswith('SELECT * FROM public.antrenori'):
            out.fetchone.return_value = trainer
            out.fetchall.return_value = [trainer]
        elif query.startswith('SELECT id_antrenor'):
            out.fetchone.return_value = trainer
            out.fetchall.return_value = [trainer]
        elif query.startswith('SELECT id_membru'):
            out.fetchone.return_value = member
            out.fetchall.return_value = [member]
        elif query.startswith('SELECT c.*,'):
            out.fetchall.return_value = [event]
        elif query.startswith('SELECT * FROM public.clase_fitness'):
            out.fetchone.return_value = event
        elif query.startswith('SELECT id_clasa,denumire'):
            out.fetchone.return_value = None if state['foreign'] else event
        elif query.startswith('SELECT m.nume,m.prenume,r.status'):
            out.fetchall.return_value = [dict(nume='Membru',prenume='Propriu',status='CONFIRMATA')]
        elif query.startswith('SELECT count(*) AS n'):
            out.fetchone.return_value = {'n':1 if state['full'] else state['booked']}
        elif query.startswith('SELECT id_rezervare,status'):
            out.fetchone.return_value = {'id_rezervare':30,'status':'CONFIRMATA'} if state['duplicate'] else None
        elif query.startswith('SELECT c.id_clasa,c.data_ora_start,r.status'):
            out.fetchone.return_value = None if state['foreign'] else dict(event,status='CONFIRMATA')
        elif query.startswith('SELECT 1 FROM public.'):
            out.fetchone.return_value = {'exists':1} if state['conflict'] else None
        elif query.startswith('SELECT p.*,'):
            out.fetchall.return_value = [appointment]
        elif query.startswith('SELECT * FROM public.programari_personale'):
            out.fetchone.return_value = None if state['foreign'] else appointment
        elif query.startswith("SELECT 'Clasă'"):
            out.fetchall.return_value = [dict(tip='Clasă',titlu='Clasa mea',data_ora_start=future,durata_minute=60)]
        elif query.startswith('SELECT p.id_plata'):
            out.fetchall.return_value = [payment]
            out.fetchmany.side_effect = [[payment], []]
        elif query.startswith('SELECT status_plata,count'):
            out.fetchall.return_value = [dict(status_plata='EFECTUATA',numar=1,total=Decimal('180'))]
        elif query.startswith('SELECT to_char'):
            out.fetchall.return_value = [dict(luna='2026-11',numar=1,total=Decimal('180'))]
        elif query.startswith('SELECT * FROM public.tipuri_abonamente'):
            out.fetchone.return_value = dict(id_tip=3,denumire='Lunar',pret=Decimal('180'),durata_zile=30,descriere='Test')
        elif query.startswith('SELECT id_tip,denumire'):
            out.fetchone.return_value = {'id_tip':3,'denumire':'Lunar'}
        elif query.startswith('DELETE') and state['related']:
            raise psycopg.errors.ForeignKeyViolation()
        elif query.startswith('UPDATE public.antrenori'):
            out.fetchone.return_value = {'id_antrenor':8}
        return out
    db.execute.side_effect = execute
    state['future'] = future
    state['payment'] = payment
    return state


def writes(db):
    return [call for call in db.execute.call_args_list if call.args[0].startswith(('INSERT','UPDATE','DELETE'))]


READ_MATRIX = [
    ('/antrenori', {'ADMIN'}),('/antrenori/nou', {'ADMIN'}),('/antrenori/8/editare', {'ADMIN'}),
    ('/antrenori/8/stergere', {'ADMIN'}),('/clase', {'ADMIN','ANTRENOR','MEMBRU'}),
    ('/clase/nou', {'ADMIN'}),('/clase/10/editare', {'ADMIN'}),('/clase/10/stergere', {'ADMIN'}),
    ('/clase/10/participanti', {'ADMIN','ANTRENOR'}),('/programari', {'ADMIN','ANTRENOR','MEMBRU'}),
    ('/programari/nou', {'ADMIN','MEMBRU','ANTRENOR'}),('/programul-meu', {'ANTRENOR'}),
    ('/plati', {'ADMIN','MEMBRU'}),('/rapoarte', {'ADMIN'}),('/rapoarte/plati.csv', {'ADMIN'}),
    ('/conturi/1/editare', {'ADMIN'}),('/abonamente/tipuri/3/editare', {'ADMIN'}),
    ('/abonamente/tipuri/3/stergere', {'ADMIN'}),
]


@pytest.mark.parametrize('role', ['ADMIN','ANTRENOR','MEMBRU'])
@pytest.mark.parametrize('path,allowed', READ_MATRIX)
def test_page_access_matrix(client, db, world, role, path, allowed):
    world['role'] = role
    signed_in(client)
    response = client.get(path)
    assert response.status_code == (200 if role in allowed else 403), response.text
    if role not in allowed:
        assert len(db.execute.call_args_list) == 1  # Doar încărcarea identității.
    assert not writes(db)


@pytest.mark.parametrize('path,allowed', READ_MATRIX)
def test_new_pages_redirect_anonymous(client, path, allowed):
    assert client.get(path).status_code == 302


@pytest.mark.parametrize('role,heading', [('ADMIN','ADMINISTRATOR'),('ANTRENOR','Inspiră următorul progres.'),
                                         ('MEMBRU','Mai aproape de obiectivul tău.')])
def test_distinct_dashboard_and_navigation(client, db, world, role, heading):
    world['role'] = role
    signed_in(client)
    # Dashboard-ul are propriile interogări; rezultatele goale sunt suficiente pentru această verificare.
    original = db.execute.side_effect
    def execute(query, params=None):
        if 'AS programari' in query or 'AS membri' in query:
            out = Mock()
            out.fetchone.return_value = {'programari':0}
            return out
        return original(query, params)
    db.execute.side_effect = execute
    response = client.get('/')
    assert response.status_code == 200
    assert heading in response.text
    assert f'data-role="{role}"' in response.text
    if role != 'ADMIN':
        assert 'href="/conturi"' not in response.text
        assert 'href="/antrenori"' not in response.text
        assert 'href="/rapoarte"' not in response.text


@pytest.mark.parametrize('real_role', ['MEMBRU','ANTRENOR'])
def test_visual_admin_selection_never_elevates_role(client, db, world, real_role):
    world['role'] = real_role
    token = csrf(client, '/autentificare?profil=ADMIN')
    response = client.post('/autentificare',data={'csrf_token':token,'profil':'ADMIN','role':'ADMIN',
        'username':'test_admin','password':'test-password-123'})
    assert response.status_code == 302
    with client.session_transaction() as session:
        assert session['user_id'] == 1
        assert 'role' not in session and 'rol' not in session
    assert client.get('/conturi').status_code == 403
    assert client.get('/antrenori').status_code == 403


def test_login_cards_and_progressive_form(client):
    response = client.get('/autentificare')
    for role in ['ADMIN','ANTRENOR','MEMBRU']:
        assert f'data-login-role="{role}"' in response.text
    assert 'id="login-form" hidden' in response.text
    assert 'id="login-form" hidden' not in client.get('/autentificare?profil=MEMBRU').text


@pytest.mark.parametrize('role,key,value', [('MEMBRU','id_membru',7),('ANTRENOR','id_antrenor',8)])
def test_personal_appointment_list_ignores_querystring_profile(client, db, world, role, key, value):
    world['role'] = role
    signed_in(client)
    assert client.get('/programari?' + key + '=999').status_code == 200
    call = next(c for c in db.execute.call_args_list if c.args[0].startswith('SELECT p.*,'))
    assert f'WHERE p.{key}=%s' in call.args[0]
    assert call.args[1] == (value,)


def test_member_payment_history_is_scoped(client, db, world):
    world['role'] = 'MEMBRU'
    signed_in(client)
    assert client.get('/plati?id_membru=999').status_code == 200
    call = db.execute.call_args_list[-1]
    assert 'WHERE a.id_membru=%s' in call.args[0]
    assert call.args[1] == (7,)


def test_trainer_cannot_see_other_class_participants(client, db, world):
    world.update(role='ANTRENOR',foreign=True)
    signed_in(client)
    assert client.get('/clase/999/participanti').status_code == 404
    call = db.execute.call_args_list[-1]
    assert 'AND id_antrenor=%s' in call.args[0] and call.args[1] == (999,8)
    assert not any(c.args[0].startswith('SELECT m.nume') for c in db.execute.call_args_list)


def test_trainer_participants_query_also_has_owner_filter(client, db, world):
    world['role'] = 'ANTRENOR'
    signed_in(client)
    assert client.get('/clase/10/participanti').status_code == 200
    call = db.execute.call_args_list[-1]
    assert 'AND c.id_antrenor=%s' in call.args[0] and call.args[1] == (10,8)
    assert 'email' not in call.args[0] and 'salariu' not in call.args[0]


@pytest.mark.parametrize('role,key,value', [('ANTRENOR','id_antrenor',8),('MEMBRU','id_membru',7)])
def test_foreign_appointment_status_returns_404(client, db, world, role, key, value):
    token = csrf(client)
    world.update(role=role,foreign=True)
    signed_in(client)
    response = client.post('/programari/999/status',data={'csrf_token':token,'status':'ANULATA',key:'999'})
    assert response.status_code == 404
    call = db.execute.call_args_list[-1]
    assert f'AND {key}=%s' in call.args[0] and call.args[1] == (999,value)
    assert not writes(db)


@pytest.mark.parametrize('role', ['ADMIN','ANTRENOR'])
def test_finalize_own_completed_time_slot(client, db, world, role):
    token = csrf(client)
    world.update(role=role,past=True)
    signed_in(client)
    response = client.post('/programari/20/status',data={'csrf_token':token,'status':'FINALIZATA'})
    assert response.status_code == 302
    update = writes(db)[0]
    assert update.args[1][:2] == ('FINALIZATA',20)
    if role == 'ANTRENOR':
        assert 'AND id_antrenor=%s' in update.args[0] and update.args[1][-1] == 8


def test_member_cannot_mark_session_completed(client, db, world):
    token = csrf(client)
    world['role'] = 'MEMBRU'
    signed_in(client)
    assert client.post('/programari/20/status',data={'csrf_token':token,'status':'FINALIZATA'}).status_code == 400
    assert not writes(db)


@pytest.mark.parametrize('changes', [{'role':'ANTRENOR'}, {'role':'MEMBRU','past':True},
                                   {'role':'ANTRENOR','finished':True}])
def test_invalid_appointment_transition_does_not_update(client, db, world, changes):
    token = csrf(client)
    world.update(changes)
    signed_in(client)
    status = 'ANULATA' if changes['role'] == 'MEMBRU' else 'FINALIZATA'
    assert client.post('/programari/20/status',data={'csrf_token':token,'status':status}).status_code == 302
    assert not writes(db)


@pytest.mark.parametrize('problem', ['full','duplicate','past','conflict'])
def test_reservation_rejects_full_duplicate_started_or_overlap(client, db, world, problem):
    token = csrf(client)
    world.update(role='MEMBRU', **{problem:True})
    signed_in(client)
    assert client.post('/clase/10/rezervare',data={'csrf_token':token,'id_membru':'999'}).status_code == 302
    assert not writes(db)
    db.rollback.assert_called_once()


def test_reservation_uses_session_member_and_locks_capacity(client, db, world):
    token = csrf(client)
    world['role'] = 'MEMBRU'
    signed_in(client)
    assert client.post('/clase/10/rezervare',data={'csrf_token':token,'id_membru':'999'}).status_code == 302
    insert = writes(db)[0]
    assert insert.args[1] == (7,10)
    assert 'ON CONFLICT' in insert.args[0]  # Refolosire după anulare, fără dublare UNIQUE.
    locks = [c.args[0] for c in db.execute.call_args_list if 'FOR UPDATE' in c.args[0]]
    assert 'public.membri' in locks[0] and 'public.clase_fitness' in locks[1]
    db.commit.assert_called_once()


@pytest.mark.parametrize('foreign', [True, False])
def test_member_can_cancel_only_own_reservation(client, db, world, foreign):
    token = csrf(client)
    world.update(role='MEMBRU',foreign=foreign)
    signed_in(client)
    assert client.post('/rezervari/30/anulare',data={'csrf_token':token}).status_code == (404 if foreign else 302)
    if foreign:
        assert not writes(db)
    else:
        update = writes(db)[0]
        assert 'AND id_membru=%s' in update.args[0] and update.args[1] == (30,7)


def test_member_appointment_ignores_forged_member(client, db, world):
    token = csrf(client)
    world['role'] = 'MEMBRU'
    signed_in(client)
    data = dict(csrf_token=token,id_membru='999',id_antrenor='8',
                data_ora_start=world['future'].isoformat(),durata_minute='60',observatii='Test')
    assert client.post('/programari/nou',data=data).status_code == 302
    insert = writes(db)[0]
    assert insert.args[1][:2] == (7,8)
    assert 'PROGRAMATA' in insert.args[0]
    db.commit.assert_called_once()


def test_appointment_conflict_does_not_create_record(client, db, world):
    token = csrf(client)
    world.update(role='MEMBRU',conflict=True)
    signed_in(client)
    data = dict(csrf_token=token,id_antrenor='8',data_ora_start=world['future'].isoformat(),durata_minute='60')
    assert client.post('/programari/nou',data=data).status_code == 200
    assert not writes(db)
    db.rollback.assert_called_once()


@pytest.mark.parametrize('related', [False,True])
@pytest.mark.parametrize('path', ['/antrenori/8/stergere','/clase/10/stergere','/abonamente/tipuri/3/stergere'])
def test_admin_delete_preserves_foreign_keys(client, db, world, related, path):
    token = csrf(client)
    signed_in(client)
    world['related'] = related
    assert client.post(path,data={'csrf_token':token}).status_code == 302
    if related:
        db.rollback.assert_called_once()
        db.commit.assert_not_called()
    else:
        db.commit.assert_called_once()


@pytest.mark.parametrize('changes', [{'durata_minute':'0'},{'durata_minute':'481'},
                                    {'data_ora_start':'bad'},{'data_ora_start':'2020-01-01T12:00'},
                                    {'data_ora_start':'2999-01-01T12:00+02:00'}])
def test_schedule_validation(changes):
    values = dict(data_ora_start=(datetime.now()+timedelta(days=1)).isoformat(),durata_minute='60') | changes
    with pytest.raises(ValueError):
        event_values(values)


def test_csv_export_is_admin_only_and_escapes_formulas(client, db, world):
    signed_in(client)
    world['payment']['nume'] = '=HYPERLINK("example.com")'
    response = client.get('/rapoarte/plati.csv')
    assert response.status_code == 200
    assert response.headers['Content-Disposition'].endswith('fitness-manager-plati.csv"')
    assert "'=HYPERLINK" in response.text
    query = db.execute.call_args_list[-1].args[0]
    assert 'public.plati' in query


POST_MATRIX = [('/antrenori/nou',{'ADMIN'}),('/antrenori/8/editare',{'ADMIN'}),
               ('/antrenori/8/stergere',{'ADMIN'}),('/clase/nou',{'ADMIN'}),
               ('/clase/10/editare',{'ADMIN'}),('/clase/10/stergere',{'ADMIN'}),
               ('/clase/10/rezervare',{'MEMBRU'}),('/rezervari/30/anulare',{'MEMBRU'}),
               ('/programari/nou',{'ADMIN','MEMBRU','ANTRENOR'}),('/conturi/1/editare',{'ADMIN'}),
               ('/abonamente/tipuri/3/editare',{'ADMIN'}),('/abonamente/tipuri/3/stergere',{'ADMIN'})]


@pytest.mark.parametrize('path,role', [(path,role) for path,allowed in POST_MATRIX
    for role in ['ADMIN','ANTRENOR','MEMBRU'] if role not in allowed])
def test_forbidden_post_cannot_bypass_ui(client, db, world, role, path):
    token = csrf(client)
    world['role'] = role
    signed_in(client)
    assert client.post(path,data={'csrf_token':token}).status_code == 403
    assert not writes(db)


@pytest.mark.parametrize('editing', [False,True])
def test_admin_creates_and_edits_trainer(client, db, world, editing):
    token = csrf(client)
    signed_in(client)
    response = client.post('/antrenori/8/editare' if editing else '/antrenori/nou',data={
        'csrf_token':token,'nume':'Test','prenume':'Antrenor','email':'new@example.com',
        'telefon':'','data_angajare':'2020-01-01','salariu':'5500.25'})
    assert response.status_code == 302
    write = writes(db)[0]
    assert ('UPDATE' if editing else 'INSERT') in write.args[0]
    assert write.args[1][5] == Decimal('5500.25')
    db.commit.assert_called_once()


@pytest.mark.parametrize('editing', [False,True])
def test_admin_creates_and_edits_class(client, db, world, editing):
    token = csrf(client)
    signed_in(client)
    response = client.post('/clase/10/editare' if editing else '/clase/nou',data={
        'csrf_token':token,'denumire':'Clasa nouă','id_antrenor':'8',
        'data_ora_start':world['future'].isoformat(),'durata_minute':'60','capacitate':'20'})
    assert response.status_code == 302
    write = writes(db)[0]
    assert ('UPDATE' if editing else 'INSERT') in write.args[0]
    assert write.args[1][:2] == ('Clasa nouă',8)
    db.commit.assert_called_once()


def test_class_with_reservations_cannot_be_moved(client, db, world):
    token = csrf(client)
    signed_in(client)
    world['booked'] = 1
    response = client.post('/clase/10/editare',data={
        'csrf_token':token,'denumire':'Clasa nouă','id_antrenor':'8',
        'data_ora_start':(world['future']+timedelta(days=1)).isoformat(),
        'durata_minute':'60','capacitate':'20'})
    assert response.status_code == 200
    assert 'nu poate fi reprogramată' in response.text
    assert not writes(db)


def test_admin_can_deactivate_member_account(client, db, world):
    token = csrf(client)
    signed_in(client)
    response = client.post('/conturi/1/editare',data={
        'csrf_token':token,'username':'member_new','email':'new@example.com'})
    assert response.status_code == 302
    update = writes(db)[0]
    assert update.args[1] == ('member_new','new@example.com',False,1)
    assert 'parola_hash' not in update.args[0] and 'id_rol' not in update.args[0]


def test_admin_can_edit_catalog_without_modifying_subscriptions(client, db, world):
    token = csrf(client)
    signed_in(client)
    response = client.post('/abonamente/tipuri/3/editare',data={
        'csrf_token':token,'denumire':'Lunar nou','durata_zile':'31','pret':'190.00','descriere':''})
    assert response.status_code == 302
    update = writes(db)[0]
    assert 'UPDATE public.tipuri_abonamente' in update.args[0]
    assert update.args[1] == ('Lunar nou',31,Decimal('190.00'),None,3)
    assert len(writes(db)) == 1


@pytest.mark.parametrize('path,allowed', POST_MATRIX)
def test_mutations_require_csrf(client, db, world, path, allowed):
    world['role'] = sorted(allowed)[0]
    signed_in(client)
    assert client.post(path,data={}).status_code == 400
    assert not writes(db)
