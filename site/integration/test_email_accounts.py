"""Rulează exclusiv cu un server PostgreSQL nou pe un socket privat și un expeditor simulat."""
import hashlib
import os
import secrets
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import psycopg
import pytest
from psycopg.rows import dict_row
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'site'), str(ROOT)]
from fitness_manager import create_app, mail_delivery


@pytest.fixture(scope='module')
def database():
    with tempfile.TemporaryDirectory(dir='/tmp', prefix='fm-email-') as name, pytest.MonkeyPatch.context() as mp:
        for key in list(os.environ):
            if key.startswith('PG'):
                mp.delenv(key)
        mp.setenv('FITNESS_PRODUCTION', '0')
        mp.setenv('PYTHON_DOTENV_DISABLED', '1')
        bindir = Path(subprocess.check_output(['pg_config', '--bindir'], text=True).strip())
        data = Path(name) / 'data'
        def pg(command, *args):
            subprocess.run([bindir / command, *args], check=True, stdout=subprocess.DEVNULL)
        pg('initdb', '-D', data, '-U', 'test_mail', '--no-locale', '-E', 'UTF8', '-A', 'trust')
        pg('pg_ctl', '-D', data, '-l', Path(name)/'postgres.log', '-o',
           f"-k {name} -p 54839 -c listen_addresses=''", '-w', 'start')
        try:
            dsn = f'host={name} port=54839 user=test_mail dbname=postgres'
            with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
                assert Path(db.execute('SHOW data_directory').fetchone()['data_directory']).resolve() == data.resolve()
                for fn in ('01_schema.sql', '02_indexuri.sql', '05_planuri_antrenament.sql'):
                    pg('psql', '-Xq', '-v', 'ON_ERROR_STOP=1', '-d', dsn, '-f', ROOT / 'database'/fn)
                db.execute("INSERT INTO roluri(denumire) VALUES ('ADMIN')")
                db.execute("""INSERT INTO utilizatori(username,email,parola_hash,id_rol,activ)
                    SELECT 'legacy','legacy@example.test',%s,id_rol,true FROM roluri""",
                    (generate_password_hash('legacy-password-123'),))
                pg('psql', '-Xq', '-v', 'ON_ERROR_STOP=1', '-d', dsn, '-f', ROOT/'database/06_verificare_email.sql')
                yield dsn, db
        finally:
            pg('pg_ctl', '-D', data, '-m', 'fast', '-w', 'stop')


@pytest.fixture
def world(database, monkeypatch):
    dsn, db = database
    db.execute('DELETE FROM limite_autentificare')
    app = create_app({'TESTING': True, 'DATABASE_URL': dsn, 'SECRET_KEY': secrets.token_hex(32),
                      'PUBLIC_ORIGIN': 'https://fitness.example.test', 'MAIL_PROVIDER': 'resend',
                      'RESEND_API_KEY': 'test-only', 'MAIL_FROM': 'fitness@example.test'})
    messages = []
    def capture(url, payload, headers):
        assert url == 'https://api.resend.com/emails' and headers['Authorization'] == 'Bearer test-only'
        messages.append(payload)
        return {'id': 'simulation'}
    monkeypatch.setattr(mail_delivery, 'post_json', capture)
    return app, db, messages


def post(client, route, **fields):
    csrf = client.get('/api/v1/session').json['data']['csrf_token']
    return client.post('/api/v1/' + route, data=fields, headers={'X-CSRFToken': csrf})


def register(client, name):
    return post(client, 'inscriere', username=name, email=name+'@example.test', nume='Test', prenume='Membru',
                password='password-one-123', password_confirm='password-one-123', role='ADMIN')


def token(messages):
    return messages[-1]['text'].split('?token=')[1].splitlines()[0]


def test_member_journey(world):
    app, db, messages = world
    client = app.test_client()
    result = register(client, 'coleg')
    assert result.status_code == 202
    assert register(client, 'COLEG').json == result.json and len(messages) == 1
    assert 'https://fitness.example.test/interfata/#/confirmare?token=' in messages[0]['text']
    first = token(messages)
    row = db.execute("SELECT * FROM utilizatori WHERE username='coleg'").fetchone()
    assert row['asteapta_email'] and not row['activ'] and row['parola_hash'].startswith('scrypt:')
    assert row['token_hash'] == hashlib.sha256(first.encode()).digest()
    assert post(client, 'login', username='coleg', password='password-one-123').status_code == 422
    assert post(client, 'inscriere/antrenor').status_code in (401, 404)
    assert post(client, 'confirmare/solicita', email='coleg@example.test').status_code == 202
    second = token(messages)
    assert first != second
    assert post(client, 'confirmare', token=first, password='password-one-123').status_code == 422
    assert post(client, 'confirmare', token=second, password='wrong').status_code == 422
    assert post(client, 'resetare', token=second, password='password-two-123', password_confirm='password-two-123').status_code == 422
    def confirm(_):
        return post(app.test_client(), 'confirmare', token=second, password='password-one-123').status_code
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(confirm, range(2))) == [200, 422]
    assert post(client, 'login', username='COLEG@EXAMPLE.TEST', password='password-one-123').status_code == 200
    assert client.get('/api/v1/session').json['data']['user']['rol'] == 'MEMBRU'
    other = app.test_client()
    forgotten = post(other, 'resetare/solicita', email='coleg@example.test')
    assert post(other, 'resetare/solicita', email='necunoscut@example.test').json == forgotten.json
    reset = token(messages)
    fields = dict(token=reset, password='password-two-123', password_confirm='password-two-123')
    assert post(other, 'resetare', **fields).status_code == 200
    assert post(other, 'resetare', **fields).status_code == 422
    assert client.get('/api/v1/session').json['data']['user'] is None
    assert post(client, 'login', username='coleg', password='password-one-123').status_code == 422
    assert post(client, 'login', username='coleg', password='password-two-123').status_code == 200


def test_legacy_admin_and_suspension(world):
    app, db, messages = world
    client = app.test_client()
    assert post(client, 'login', username='legacy', password='legacy-password-123').status_code == 200
    post(client, 'resetare/solicita', email='legacy@example.test')
    assert not messages
    post(client, 'confirmare/solicita', email='legacy@example.test')
    assert post(client, 'confirmare', token=token(messages), password='legacy-password-123').status_code == 200
    assert post(client, 'login', username='legacy@example.test', password='legacy-password-123').status_code == 200
    assert client.get('/api/v1/session').json['data']['user']['rol'] == 'ADMIN'
    assert register(app.test_client(), 'pending').status_code == 202
    uid = db.execute("SELECT id_utilizator FROM utilizatori WHERE username='pending'").fetchone()['id_utilizator']
    assert post(client, f'conturi/{uid}/activare').status_code == 404
    assert post(client, f'conturi/{uid}/editare', username='pending', email='pending@example.test', activ='da').status_code == 422
    db.execute("UPDATE utilizatori SET token_expira=now()-interval '1 second' WHERE username='pending'")
    assert post(client, 'confirmare', token=token(messages), password='password-one-123').status_code == 422
    post(client, 'resetare/solicita', email='legacy@example.test')
    before = len(messages)
    db.execute("UPDATE utilizatori SET activ=false WHERE username='legacy'")
    assert post(client, 'resetare', token=token(messages), password='another-password', password_confirm='another-password').status_code == 422
    post(client, 'confirmare/solicita', email='legacy@example.test')
    assert len(messages) == before


def test_shared_limits_and_retry_after_provider_failure(world):
    app, db, messages = world
    with patch.object(mail_delivery, 'post_json', side_effect=TimeoutError):
        assert register(app.test_client(), 'retry').status_code == 202
    for _ in range(7):
        assert post(app.test_client(), 'confirmare/solicita', email='retry@example.test').status_code == 202
    assert len(messages) == 4  # aceeași limită pentru înscriere și retrimitere
    for _ in range(25):
        assert post(app.test_client(), 'confirmare', token='absent').status_code == 422
    assert post(app.test_client(), 'resetare', token='absent').status_code == 429


def test_google_contract_no_delivery(world, monkeypatch):
    import json
    app, _, _ = world
    secret = secrets.token_hex(32)
    app.config.update(MAIL_PROVIDER='apps_script', MAIL_SIGNING_SECRET=secret,
                      APPS_SCRIPT_URL='https://script.google.com/macros/s/test/exec')
    envelopes = []
    def relay(url, envelope):
        assert url == app.config['APPS_SCRIPT_URL']
        envelopes.append(envelope)
        subprocess.run(['node', ROOT/'integrations/google-apps-script/Code.test.cjs'],
                       input=json.dumps({'secret': secret, 'envelope': envelope}), text=True, check=True)
        return {'ok': True}
    monkeypatch.setattr(mail_delivery, 'post_json', relay)
    with app.app_context():
        for purpose in ('confirmare', 'resetare'):
            mail_delivery.deliver('student@example.test', purpose, secrets.token_urlsafe(32))
    assert len(envelopes) == 2


def test_address_change_revokes_old_link_and_session(world):
    app, db, messages = world
    client = app.test_client()
    assert register(client, 'schimbare').status_code == 202
    assert post(client, 'confirmare', token=token(messages), password='password-one-123').status_code == 200
    assert post(client, 'login', username='schimbare', password='password-one-123').status_code == 200
    post(client, 'resetare/solicita', email='schimbare@example.test')
    old = token(messages)
    db.execute("UPDATE utilizatori SET email='nou@example.test' WHERE username='schimbare'")
    assert client.get('/api/v1/session').json['data']['user'] is None
    assert post(client, 'resetare', token=old, password='another-password', password_confirm='another-password').status_code == 422
    before = len(messages)
    post(client, 'resetare/solicita', email='nou@example.test')
    assert len(messages) == before
    post(client, 'confirmare/solicita', email='nou@example.test')
    assert post(client, 'confirmare', token=token(messages), password='password-one-123').status_code == 200


def test_concurrent_signup_unique_and_expired_reset(world):
    app, db, messages = world
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda name: register(app.test_client(), name), ['paralel', 'PARALEL']))
    assert all(r.status_code == 202 and r.json == results[0].json for r in results)
    assert len(messages) == 1
    assert db.execute("SELECT count(*) AS n FROM membri WHERE lower(email)='paralel@example.test'").fetchone()['n'] == 1
    client = app.test_client()
    assert post(client, 'confirmare', token=token(messages), password='password-one-123').status_code == 200
    post(client, 'resetare/solicita', email='paralel@example.test')
    db.execute("UPDATE utilizatori SET token_expira=now()-interval '1 minute' WHERE lower(username)='paralel'")
    assert post(client, 'resetare', token=token(messages), password='another-password', password_confirm='another-password').status_code == 422
