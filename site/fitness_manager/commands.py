import click
from psycopg import Error
from werkzeug.security import generate_password_hash

from .auth import ROLES
from .db import get_db


def register(app):
    @app.cli.command('create-user')
    @click.option('--username', prompt=True)
    @click.option('--email', prompt=True)
    @click.option('--role', type=click.Choice(sorted(ROLES)), prompt=True)
    @click.option('--member-id', type=click.IntRange(min=1))
    @click.option('--trainer-id', type=click.IntRange(min=1))
    @click.password_option(confirmation_prompt=True)
    def create_user(username, email, role, member_id, trainer_id, password):
        """Creează explicit un cont nou; nu activează sau modifică conturi existente."""
        username, email = username.strip(), email.strip()
        if not username or len(username) > 50 or len(email) > 100 or email.count('@') != 1 or not all(email.split('@')) or any(c.isspace() for c in email):
            raise click.ClickException('Username sau email invalid.')
        if len(password) < 12:
            raise click.ClickException('Parola trebuie să aibă minimum 12 caractere.')
        if not (role == 'ADMIN' and member_id is None and trainer_id is None
                or role == 'MEMBRU' and member_id is not None and trainer_id is None
                or role == 'ANTRENOR' and trainer_id is not None and member_id is None):
            raise click.ClickException('ADMIN fără profil; MEMBRU necesită --member-id; ANTRENOR necesită --trainer-id.')
        click.confirm('Comanda va scrie rolul (dacă lipsește) și un cont activ în baza configurată. Continui?', abort=True)
        db = get_db()
        try:
            with db.transaction():
                db.execute('INSERT INTO public.roluri (denumire) VALUES (%s) ON CONFLICT (denumire) DO NOTHING', (role,))
                db.execute('''INSERT INTO public.utilizatori
                    (username,email,parola_hash,id_rol,id_membru,id_antrenor,activ)
                    SELECT %s,%s,%s,id_rol,%s,%s,true FROM public.roluri WHERE denumire=%s''',
                    (username, email, generate_password_hash(password, method='scrypt'), member_id, trainer_id, role))
            db.commit()
        except Error:
            db.rollback()
            raise click.ClickException('Contul nu a fost creat. Verifică disponibilitatea bazei, unicitatea contului/emailului/profilului și existența profilului.') from None
        click.echo('Cont creat. Niciun cont existent nu a fost modificat.')
