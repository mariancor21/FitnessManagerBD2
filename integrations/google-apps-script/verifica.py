"""Verifică deploymentul Google fără destinatar, token de cont sau trimitere."""
import base64
import getpass
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'site'))
from fitness_manager.mail_delivery import post_json


def main():
    url = input('URL Google Web App (/exec): ').strip()
    if not re.fullmatch(r'https://script\.google\.com/macros/s/[\w-]+/exec', url):
        sys.exit('URL de deployment invalid.')
    secret = getpass.getpass('MAIL_SIGNING_SECRET (ascuns): ')
    data = dict(purpose='diagnostic', ts=int(time.time()), nonce=secrets.token_hex(16))
    payload = base64.b64encode(json.dumps(data).encode()).decode()
    signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    try:
        ok = post_json(url, dict(payload=payload, signature=signature)).get('ok')
    except (ValueError, OSError):
        sys.exit('Răspuns indisponibil. Verifică accesul Anyone, URL-ul /exec și conexiunea.')
    if ok is not True:
        sys.exit('Verifică versiunea publicată, proprietățile, ora, autorizarea MailApp și cota disponibilă.')
    print('Google a acceptat semnătura, originea și cota MailApp. Niciun mesaj expediat.')


if __name__ == '__main__':
    main()
