"""Populează manual o bază demonstrativă Neon deja inițializată."""

import click
import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from werkzeug.security import generate_password_hash

from .init_neon import neon_target, neon_tls
from fitness_manager.accounts import PROFILE_SQL, insert_account

ACCOUNTS = {
    'ADMIN': 'demo_neon_admin',
    'ANTRENOR': 'demo_neon_antrenor',
    'MEMBRU': 'demo_neon_membru',
}
TABLES = (
    'membri', 'antrenori', 'specializari', 'antrenori_specializari',
    'tipuri_abonamente', 'abonamente', 'plati', 'clase_fitness',
    'rezervari_clase', 'programari_personale', 'utilizatori',
    'planuri_antrenament', 'exercitii_plan', 'echipamente', 'mentenanta', 'inghetari',
)


def demo_email(username):
    return f'{username}@example.com'


def demo_exists(db):
    accounts = db.execute("""
        SELECT u.username, u.email, r.denumire AS role,
               m.email AS member_email, a.email AS trainer_email
        FROM public.utilizatori u
        JOIN public.roluri r ON r.id_rol = u.id_rol
        LEFT JOIN public.membri m ON m.id_membru = u.id_membru
        LEFT JOIN public.antrenori a ON a.id_antrenor = u.id_antrenor
        WHERE u.username = ANY(%s)
    """, (list(ACCOUNTS.values()),)).fetchall()
    return len(accounts) == len(ACCOUNTS) and all(
        ACCOUNTS.get(account['role']) == account['username']
        and account['email'] == demo_email(account['username'])
        and account['member_email'] == (account['email'] if account['role'] == 'MEMBRU' else None)
        and account['trainer_email'] == (account['email'] if account['role'] == 'ANTRENOR' else None)
        for account in accounts
    )


def require_empty(db):
    checks = [
        sql.SQL('EXISTS (SELECT 1 FROM {})').format(sql.Identifier('public', table))
        for table in TABLES
    ]
    if db.execute(sql.SQL('SELECT {} AS has_data').format(sql.SQL(' OR ').join(checks))).fetchone()['has_data']:
        raise click.ClickException('Baza conține deja date de aplicație. Folosește o bază demonstrativă goală.')


def seed_demo(db, password_hashes):
    with db.transaction():
        db.execute("SET LOCAL lock_timeout = '10s'")
        db.execute("SET LOCAL timezone = 'Europe/Bucharest'")
        db.execute('SELECT pg_advisory_xact_lock(470233, 1)')
        if demo_exists(db):
            return False
        tables = sql.SQL(', ').join(sql.Identifier('public', table) for table in (*TABLES, 'roluri'))
        db.execute(sql.SQL('LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE').format(tables))
        if demo_exists(db):
            return False
        require_empty(db)

        trainers = [
            db.execute(PROFILE_SQL['ANTRENOR']['insert'], ('Demo', name, email, None)).fetchone()['id']
            for name, email in (
                ('Ana', demo_email(ACCOUNTS['ANTRENOR'])),
                ('Mihai', 'demo_neon_antrenor2@example.com'),
            )
        ]
        members = [
            db.execute(PROFILE_SQL['MEMBRU']['insert'], ('Demo', name, email, None)).fetchone()['id']
            for name, email in (
                ('Ioana', demo_email(ACCOUNTS['MEMBRU'])),
                ('Andrei', 'demo_neon_membru2@example.com'),
                ('Elena', 'demo_neon_membru3@example.com'),
            )
        ]
        for role, profile_id in (('ADMIN', None), ('ANTRENOR', trainers[0]), ('MEMBRU', members[0])):
            username = ACCOUNTS[role]
            insert_account(db, {'username': username, 'email': demo_email(username)},
                           password_hashes[role], profile_id, role, active=True)

        plan = db.execute("""
            INSERT INTO public.tipuri_abonamente (denumire, durata_zile, pret, descriere)
            VALUES ('Demo Lunar', 30, 180.00, 'Abonament fictiv pentru demonstrație')
            RETURNING id_tip, durata_zile, pret
        """).fetchone()
        for member, days_ago in zip(members, (25, 10, 0), strict=True):
            subscription = db.execute("""
                INSERT INTO public.abonamente (id_membru, id_tip, data_start, data_sfarsit, status)
                VALUES (%s, %s, CURRENT_DATE - %s, CURRENT_DATE - %s + %s, 'ACTIV')
                RETURNING id_abonament
            """, (member, plan['id_tip'], days_ago, days_ago, plan['durata_zile'])).fetchone()
            db.execute("""
                INSERT INTO public.plati (id_abonament, suma, metoda_plata, status_plata)
                VALUES (%s, %s, 'CARD', 'EFECTUATA')
            """, (subscription['id_abonament'], plan['pret']))

        for name, trainer, days_ahead in (
            ('Demo Yoga', trainers[0], 1),
            ('Demo Forță', trainers[1], 2),
            ('Demo Mobilitate', trainers[0], 3),
            ('Demo Circuit', trainers[1], 4),
        ):
            db.execute("""
                INSERT INTO public.clase_fitness
                    (id_antrenor, denumire, data_ora_start, durata_minute, capacitate, descriere)
                VALUES (%s, %s, CURRENT_DATE + %s + TIME '18:00', 60, 10, 'Clasă fictivă')
            """, (trainer, name, days_ahead))
        return True


@click.command()
def main():
    """Creează date fictive și conturi funcționale într-o bază Neon de demonstrație."""
    url, host, port = neon_target()
    try:
        with psycopg.connect(url, autocommit=True, connect_timeout=15, port=port,
                             row_factory=dict_row, **neon_tls()) as db:
            if demo_exists(db):
                click.echo('Conturile demo există deja. Nu s-au făcut modificări.')
                return
            require_empty(db)
            click.confirm(f'Populezi baza {db.info.dbname!r} de pe {host} cu date fictive?', abort=True)
            hashes = {}
            for role, username in ACCOUNTS.items():
                password = click.prompt(f'Parola pentru {username}', hide_input=True, confirmation_prompt=True)
                if not 16 <= len(password) <= 256:
                    raise click.ClickException('Folosește o parolă între 16 și 256 de caractere.')
                hashes[role] = generate_password_hash(password, method='scrypt')
            created = seed_demo(db, hashes)
    except psycopg.Error as error:
        code = error.sqlstate or type(error).__name__
        raise click.ClickException(f'Popularea a eșuat ({code}). Verifică schema, conexiunea și permisiunile.') from None
    click.echo('Datele demo au fost create.' if created else 'Conturile demo există deja. Nu s-au făcut modificări.')


if __name__ == '__main__':
    main()
