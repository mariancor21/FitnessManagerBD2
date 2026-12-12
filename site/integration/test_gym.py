from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from test_email_accounts import database, post, world
from database.seed_neon import seed_demo, ACCOUNTS


@pytest.fixture(scope='module')
def gym(database):
    _,db = database
    db.execute((Path(__file__).resolve().parents[2]/'database/07_inventar_inghetari.sql').read_text())
    db.execute((Path(__file__).resolve().parents[2]/'database/04_verificari.sql').read_text())
    # Fixture proprie pe clusterul nou; contul administrativ de test este deja prezent.
    db.execute("DELETE FROM utilizatori WHERE username='legacy'")
    seed_demo(db,{role:generate_password_hash('gym-test-password') for role in ACCOUNTS})
    return db


def login(app, role):
    client = app.test_client()
    assert post(client,'login',username=ACCOUNTS[role],password='gym-test-password').status_code==200
    return client


def test_catalog(world,gym):
    app,_,_=world
    admin,trainer,member=(login(app,r) for r in ('ADMIN','ANTRENOR','MEMBRU'))
    form=dict(denumire='Disc 20',categorie='DISC',locatie='Sala A',greutate_kg='20',cantitate='4',stare='DISPONIBIL')
    assert member.get('/api/v1/inventar').status_code==403
    assert post(trainer,'inventar',**form).status_code==403
    assert post(admin,'inventar',**(form|{'cantitate':'-1'})).status_code==400
    item=post(admin,'inventar',**form).json['data']['id_echipament']
    path=f'inventar/{item}'
    assert post(admin,path,**(form|{'stare':'DEFECT'})).status_code==200
    assert post(admin,path+'/mentenanta',data_interventie=str(date.today()),descriere='Verificare').status_code==200
    data=trainer.get('/api/v1/inventar').json['data']
    assert data['totals']['DEFECT']==4 and data['history'][0]['descriere']=='Verificare'
    assert post(admin,path+'/stergere').status_code==409
    free=post(admin,'inventar',**form).json['data']['id_echipament']
    assert post(admin,f'inventar/{free}/stergere').status_code==200


def test_freeze_and_tenure(world,gym):
    app,db,_=world
    member=login(app,'MEMBRU')
    admin=login(app,'ADMIN')
    trainer=login(app,'ANTRENOR')
    today=date.today()
    initial=member.get('/api/v1/profil').json['data']
    sub=initial['contracts'][0]
    sid=sub['id_abonament']
    mid=sub['id_membru']
    other=db.execute('SELECT id_abonament,id_membru FROM abonamente WHERE id_membru<>%s LIMIT 1',(mid,)).fetchone()
    db.execute("UPDATE membri SET data_inscriere=CURRENT_DATE-interval '2 years 3 months' WHERE id_membru=%s",(mid,))
    assert member.get('/api/v1/profil/'+str(other['id_membru'])).status_code==403
    assert trainer.get('/api/v1/profil/'+str(mid)).status_code==403
    assert admin.get('/api/v1/profil/'+str(mid)).json['data']['member']['ani']==2
    path=f'inghetari/{sid}/solicita'
    def freeze(c,start,days): return post(c,path,inceput=str(start),zile=str(days)).status_code
    assert post(member,f"inghetari/{other['id_abonament']}/solicita",inceput=str(today),zile='1').status_code==404
    assert freeze(admin,today,1)==403
    for start,days in [(today,0),(today,6),(today-timedelta(days=1),1)]:
        assert freeze(member,start,days)==409
    def race(_): return freeze(login(app,'MEMBRU'),today,1)
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(race,range(2)))==[200,409]
    assert freeze(member,today+timedelta(days=1),5)==409
    assert freeze(member,today+timedelta(days=1),4)==200
    final=member.get('/api/v1/profil').json['data']
    assert final['paid_days']==initial['paid_days']==30
    assert final['contracts'][0]['zile_ramase']==sub['zile_ramase']+5
    assert len(admin.get('/api/v1/inghetari').json['data']['requests'])==2
    assert db.execute("SELECT count(*) AS n FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'").fetchone()['n']==18
    assert db.execute("SELECT count(*) AS n FROM pg_constraint WHERE connamespace='public'::regnamespace AND contype='f'").fetchone()['n']==18
    trainer_id=db.execute('SELECT min(id_antrenor) AS id FROM antrenori').fetchone()['id']
    def activity(day):
        return dict(id_antrenor=str(trainer_id),data_ora_start=datetime.combine(day,time(13)).isoformat(timespec='minutes'),durata_minute='45')
    event=today+timedelta(days=1)
    assert post(member,'programari/nou',**activity(event)).status_code==422
    cid=db.execute("INSERT INTO clase_fitness(id_antrenor,denumire,data_ora_start,durata_minute,capacitate) VALUES (%s,'Clasa Test',%s,45,6) RETURNING id_clasa",(trainer_id,datetime.combine(event,time(10)))).fetchone()['id_clasa']
    assert post(member,f'clase/{cid}/rezervare').status_code==422
    after=today+timedelta(days=5)
    assert post(member,'programari/nou',**activity(after)).status_code==200
    # Interval separat, cu programare existentă.
    later=after+timedelta(days=1)
    assert post(member,'programari/nou',**activity(later)).status_code==200
    assert freeze(member,later,1)==409


def test_last_day_next_contract_and_existing_class(world,gym):
    app,db,_ = world
    member=login(app,'MEMBRU')
    sub=member.get('/api/v1/profil').json['data']['contracts'][0]
    sid,mid=sub['id_abonament'],sub['id_membru']
    # Izolează verificarea de celelalte perioade din fixture.
    db.execute('UPDATE abonamente SET data_sfarsit=CURRENT_DATE+30 WHERE id_abonament=%s',(sid,))
    start=date.today()+timedelta(days=29)
    path=f'inghetari/{sid}/solicita'
    fields={'inceput':str(start),'zile':'5'}
    next_id=db.execute("""INSERT INTO abonamente(id_membru,id_tip,data_start,data_sfarsit)
        VALUES (%s,%s,%s,%s) RETURNING id_abonament""",(mid,sub['id_tip'],start+timedelta(days=1),start+timedelta(days=15))).fetchone()['id_abonament']
    assert post(member,path,**fields).status_code==409
    db.execute("UPDATE abonamente SET status='ANULAT' WHERE id_abonament=%s",(next_id,))
    trainer=db.execute('SELECT min(id_antrenor) AS id FROM antrenori').fetchone()['id']
    cid=db.execute("INSERT INTO clase_fitness(id_antrenor,denumire,data_ora_start,durata_minute,capacitate) VALUES (%s,'Test',%s,45,2) RETURNING id_clasa",(trainer,datetime.combine(start,time(19)))).fetchone()['id_clasa']
    assert post(member,f'clase/{cid}/rezervare').status_code==200
    assert post(member,path,**fields).status_code==409
    db.execute("UPDATE rezervari_clase SET status='ANULATA' WHERE id_clasa=%s",(cid,))
    assert post(member,path,**fields).status_code==200
    assert db.execute('SELECT data_sfarsit FROM abonamente WHERE id_abonament=%s',(sid,)).fetchone()['data_sfarsit']==start+timedelta(days=6)


def test_email_login_after_migration_07(world,gym):
    from test_email_accounts import register, token
    app,_,messages=world
    client=app.test_client()
    assert register(client,'membru07').status_code==202
    assert post(client,'confirmare',token=token(messages),password='password-one-123').status_code==200
    assert post(client,'login',username='MEMBRU07@EXAMPLE.TEST',password='password-one-123').status_code==200
    profile=client.get('/api/v1/profil').json['data']
    assert profile['contracts']==[] and profile['paid_days']==0
