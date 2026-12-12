import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import psycopg
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fitness_manager import create_app
from fitness_manager import email_accounts, auth_limits, accounts, auth, commands, subscriptions, views, activities, staff, finance


@pytest.fixture(autouse=True)
def no_real_database(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Testele nu au voie să deschidă o conexiune PostgreSQL reală.')
    monkeypatch.setattr(psycopg, 'connect', forbidden)


@pytest.fixture
def db(monkeypatch):
    connection = Mock()
    connection.transaction.side_effect = lambda: nullcontext()
    connection.execute.return_value.fetchall.return_value = []
    for module in (auth_limits, email_accounts, auth, views, commands, accounts, subscriptions, activities, staff, finance):
        monkeypatch.setattr(module, 'get_db', lambda: connection)
    monkeypatch.setattr(auth, 'limit_ip', lambda *args: None)
    monkeypatch.setattr(auth, 'admit', lambda *args: True)
    monkeypatch.setattr(email_accounts, 'limit_ip', lambda *args: None)
    monkeypatch.setattr(email_accounts, 'admit', lambda *args: True)
    return connection


@pytest.fixture
def app():
    return create_app({'TESTING': True, 'SECRET_KEY': 'test-only-key-32-characters-minimum',
                       'DATABASE_URL': 'postgresql://unused/never_connected',
                       'PUBLIC_ORIGIN': 'https://test.invalid', 'MAIL_PROVIDER': 'resend',
                       'MAIL_FROM': 'fitness@example.test', 'RESEND_API_KEY': 'unit-test-only'})


@pytest.fixture
def client(app):
    return app.test_client()
