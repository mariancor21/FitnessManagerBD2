import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import psycopg
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fitness_manager import create_app
from fitness_manager import accounts, auth, commands, subscriptions, views, activities, staff, finance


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
    for module in (auth, views, commands, accounts, subscriptions, activities, staff, finance):
        monkeypatch.setattr(module, 'get_db', lambda: connection)
    return connection


@pytest.fixture
def app():
    return create_app({'TESTING': True, 'SECRET_KEY': 'test-only-key-32-characters-minimum',
                       'DATABASE_URL': 'postgresql://unused/never_connected'})


@pytest.fixture
def client(app):
    return app.test_client()
