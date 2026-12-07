import re

import certifi
import psycopg
from flask import current_app, g
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row


def neon_host(url):
    try:
        params = conninfo_to_dict(url)
    except psycopg.ProgrammingError:
        raise ValueError('DATABASE_URL Neon este invalid.') from None
    host = params.get('host', '')
    if (not re.fullmatch(r'ep-[a-z0-9-]+(?:\.[a-z0-9-]+)*\.neon\.tech', host)
            or not params.get('dbname') or params.get('hostaddr') or params.get('service')):
        raise ValueError('DATABASE_URL trebuie să indice o singură bază Neon, prin hostname.')
    return host


def neon_tls():
    return {'sslmode': 'verify-full', 'sslrootcert': certifi.where(),
            'channel_binding': 'require', 'gssencmode': 'disable'}


def get_db():
    if 'db' not in g:
        options = '-c search_path=public -c statement_timeout=10000'
        tls = {}
        if current_app.config.get('NEON_TLS'):
            tls = neon_tls()
            options += ' -c timezone=Europe/Bucharest'
        g.db = psycopg.connect(current_app.config['DATABASE_URL'],
                               row_factory=dict_row, connect_timeout=5,
                               options=options, **tls)
    return g.db


def close_db(error=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()
