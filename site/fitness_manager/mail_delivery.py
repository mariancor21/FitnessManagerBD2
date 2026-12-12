"""Transport HTTPS server–server pentru mesajele tranzacționale."""
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
import base64
import hashlib
import hmac
import json
import re
import secrets
import ssl
import time
from urllib import request
from urllib.parse import urlsplit

import certifi
from flask import current_app

SUBJECT = {'confirmare': 'Confirmă adresa de e-mail', 'resetare': 'Resetează parola'}


def valid_address(value):
    # MailApp acceptă liste separate prin virgulă. Permitem exact un destinatar.
    return len(value) <= 100 and re.fullmatch(
        r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", value) is not None


def origin():
    value = current_app.config['PUBLIC_ORIGIN'].rstrip('/')
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.path or parsed.query or parsed.fragment):
        raise ValueError('Originea publică trebuie să fie o origine HTTPS.')
    return value


class MailRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Apps Script livrează răspunsul JSON printr-un GET separat, fără secrete.
        if (urlsplit(req.full_url).hostname == 'script.google.com' and code in (302, 303)
                and urlsplit(newurl).scheme == 'https' and urlsplit(newurl).hostname == 'script.googleusercontent.com'):
            return request.Request(newurl, method='GET')
        raise ValueError('Redirecționare de e-mail neașteptată.')


def post_json(url, payload, headers=None):
    opener = request.build_opener(MailRedirect(), request.HTTPSHandler(
        context=ssl.create_default_context(cafile=certifi.where())))
    req = request.Request(url, data=json.dumps(payload).encode(),
                          headers={'Content-Type': 'application/json', 'User-Agent': 'FitnessManager/1', **(headers or {})})
    with opener.open(req, timeout=6) as result:
        return json.load(result)


def configured():
    cfg = current_app.config
    try:
        origin()
    except ValueError:
        return False
    if cfg['MAIL_PROVIDER'] == 'resend':
        return bool(cfg['RESEND_API_KEY']) and valid_address(cfg['MAIL_FROM'])
    return (cfg['MAIL_PROVIDER'] == 'apps_script' and len(cfg['MAIL_SIGNING_SECRET']) >= 32 and
            re.fullmatch(r'https://script\.google\.com/macros/s/[\w-]+/exec', cfg['APPS_SCRIPT_URL']) is not None)


# Fără disc și fără tokenuri în jurnale. Întreruperea unui worker se recuperează prin retrimitere.
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix='fitness-mail')
_slots = BoundedSemaphore(12)


def enqueue(email, purpose, token):
    app = current_app._get_current_object()

    def send():
        with app.app_context():
            try:
                deliver(email, purpose, token)
            except Exception as error:
                app.logger.error('Expediere e-mail nereușită (%s).', type(error).__name__)
            finally:
                _slots.release()

    if not _slots.acquire(blocking=False):
        app.logger.warning('Capacitatea de expediere a fost atinsă.')
        return
    if app.testing:
        send()
    else:
        try:
            _executor.submit(send)
        except RuntimeError:
            _slots.release()
            app.logger.error('Expeditor indisponibil.')


def deliver(email, purpose, token):
    cfg = current_app.config
    if not valid_address(email):
        raise ValueError('Destinatar invalid.')
    link = f'{origin()}/interfata/#/{purpose}?token={token}'
    if not configured():
        raise ValueError('Configurează furnizorul de e-mail.')
    if cfg['MAIL_PROVIDER'] == 'resend':
        result = post_json('https://api.resend.com/emails', {
            'from': cfg['MAIL_FROM'], 'to': [email], 'subject': 'Fitness Manager · ' + SUBJECT[purpose],
            'text': f'{SUBJECT[purpose]} în Fitness Manager:\n{link}\nDacă nu ai solicitat acest mesaj, îl poți ignora.'
        }, {'Authorization': 'Bearer ' + cfg['RESEND_API_KEY']})
        if not result.get('id'):
            raise ValueError('Expediere neconfirmată.')
    else:
        data = {'to': email, 'purpose': purpose, 'token': token, 'ts': int(time.time()), 'nonce': secrets.token_hex(16)}
        payload = base64.b64encode(json.dumps(data).encode()).decode()
        signature = hmac.new(cfg['MAIL_SIGNING_SECRET'].encode(), payload.encode(), hashlib.sha256).hexdigest()
        if post_json(cfg['APPS_SCRIPT_URL'], {'payload': payload, 'signature': signature}).get('ok') is not True:
            raise ValueError('Expediere neconfirmată.')
