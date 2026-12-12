import hashlib
import hmac

from flask import abort, current_app, request
from .db import get_db


def admit(scope, identity, maximum, seconds):
    key = hmac.new(current_app.secret_key.encode(), f'{scope}:{identity}'.encode(), hashlib.sha256).digest()
    db = get_db()
    db.execute('DELETE FROM public.limite_autentificare WHERE expira <= now()')
    admitted = db.execute('''INSERT INTO public.limite_autentificare AS l (cheie,expira,cereri)
        VALUES (%s,now()+make_interval(secs => %s),1)
        ON CONFLICT (cheie) DO UPDATE SET cereri=l.cereri+1 WHERE l.cereri < %s
        RETURNING cereri''', (key, seconds, maximum)).fetchone()
    db.commit()
    return admitted is not None


def limit_ip(scope, maximum):
    if not admit(scope, request.remote_addr or 'shared', maximum, 600):
        abort(429)
