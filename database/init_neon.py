"""Inițializează manual schema aplicației într-o bază Neon goală."""

import os
import re
import sys
from pathlib import Path

import click
import psycopg
from psycopg.conninfo import conninfo_to_dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'site'))
from fitness_manager.db import neon_host, neon_tls

SQL_DIR = Path(__file__).resolve().parent
SCHEMA_FILES = ('01_schema.sql', '02_indexuri.sql', '05_planuri_antrenament.sql', '06_verificare_email.sql', '07_inventar_inghetari.sql')


def install_schema(db):
    with db.transaction():
        db.execute("SET LOCAL lock_timeout = '10s'")
        db.execute('SELECT pg_advisory_xact_lock(470233, 1)')
        if db.execute("""
            SELECT 1 FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
            LIMIT 1
        """).fetchone():
            raise click.ClickException('Schema public conține deja obiecte. Alege o bază Neon goală.')
        for filename in SCHEMA_FILES:
            sql = (SQL_DIR / filename).read_text(encoding='utf-8')
            # Scripturile existente rămân executabile și individual. Aici
            # tranzacția exterioară aplică toate fișierele împreună.
            sql = re.sub(r'(?m)^(?:BEGIN|COMMIT);[ \t]*$', '', sql)
            db.execute(sql)


def neon_target():
    url = os.getenv('DATABASE_URL')
    if not url:
        raise click.ClickException('Setează DATABASE_URL cu URL-ul direct Neon.')
    try:
        host = neon_host(url)
    except ValueError as error:
        raise click.ClickException(str(error)) from None
    if host.split('.', 1)[0].endswith('-pooler'):
        raise click.ClickException('Pentru inițializare folosește URL-ul direct din Neon, cu pooling dezactivat.')
    params = conninfo_to_dict(url)
    if not params.get('user') or not params.get('password'):
        raise click.ClickException('DATABASE_URL trebuie să includă utilizatorul și parola Neon.')
    if os.getenv('PGHOSTADDR') or os.getenv('PGSERVICE'):
        raise click.ClickException('Elimină PGHOSTADDR și PGSERVICE înainte de inițializare.')
    return url, host, params.get('port') or '5432'


@click.command()
def main():
    url, host, port = neon_target()
    try:
        with psycopg.connect(
            url, autocommit=True, connect_timeout=15, port=port, **neon_tls()
        ) as db:
            database = db.info.dbname
            click.confirm(f'Inițializezi schema public în baza {database!r} de pe {host}?', abort=True)
            install_schema(db)
    except psycopg.Error as error:
        code = error.sqlstate or type(error).__name__
        raise click.ClickException(f'Inițializarea a eșuat ({code}). Verifică URL-ul Neon, TLS și permisiunile.') from None
    click.echo('Schema și indexurile au fost create. Baza este pregătită pentru conturile demo.')


if __name__ == '__main__':
    main()
