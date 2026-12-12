# Publicare FitnessManagerBD2 pe Render și Neon

Pentru producția existentă, utilizatorul a confirmat aplicarea migrării 06. Urmează [publicarea extensiei 07](EXTENSII_07.md). Configurarea e-mailului este descrisă în [ghidului pentru conturi și e-mail](CONTURI_SI_EMAIL.md).

Un singur **Web Service** Render rulează Flask cu Gunicorn. Flask servește build-ul React la `/interfata/`, API-ul la `/api/v1/` și păstrează paginile clasice, inclusiv `/autentificare`. Folosește `https://<serviciu>.onrender.com/interfata/` ca adresă de prezentare. React folosește rute cu hash, de exemplu `/interfata/#/calendar`. Browserul trimite cookie-ul și antetul CSRF către același origin. În producție nu sunt necesare CORS, un proxy Vite sau reguli SPA de rescriere. Proxy-ul din Vite rămâne pentru dezvoltare.

## 1. Pregătește baza Neon și administratorul

În Neon Console, creează un proiect separat pentru demonstrație și o bază goală, de exemplu `fitnessmanagerbd2_demo`. Alege PostgreSQL 17 pentru compatibilitate cu baza verificată local și o regiune apropiată de Frankfurt. În **Connect**, selectează baza și rolul proprietar, dezactivează **Connection pooling** și copiază URL-ul direct complet. [Documentația Neon pentru conexiuni](https://neon.com/docs/connect/connect-from-any-app)

Din rădăcina repository-ului, în Terminal pe Mac cu zsh:

```zsh
site/.venv/bin/python -m pip install -r site/requirements.txt
(
  read -rs 'DATABASE_URL?Lipește URL-ul direct Neon și apasă Enter: '
  printf '\n'
  export DATABASE_URL
  export FITNESS_PRODUCTION=1
  export SECRET_KEY="$(site/.venv/bin/python -c 'import secrets; print(secrets.token_hex(32))')"
  site/.venv/bin/python database/init_neon.py &&
    site/.venv/bin/python -m flask --app site/app.py create-user \
      --username demo_admin --email demo-admin@example.com --role ADMIN
)
```

Confirmă numele serverului și al bazei afișate de script. Schema de bază, indexurile, planurile de antrenament, verificarea e-mailului și extensia 07 se aplică într-o singură tranzacție. Scriptul refuză o schemă `public` care conține deja relații și nu folosește popularea `03_date_test.sql` sau datele locale. În Neon SQL Editor poți confirma inițializarea cu `SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE';` Rezultatul așteptat după 07 este **18**.

Comanda `create-user` cere parola de două ori, cu tastarea ascunsă, apoi confirmarea scrierii. Folosește o parolă unică, aleatorie, de minimum 16 caractere și păstreaz-o într-un manager de parole. Aplicația stochează hash-ul scrypt. Variabilele din bloc există numai în acel subshell, iar cheia folosită de CLI poate fi diferită de cea generată în Render. Dacă schema a fost creată dar comanda pentru ADMIN a eșuat, repetă blocul cu doar comanda `flask ... create-user`, după ce verifici dacă există deja contul.

## 2. Verifică ce urmează să publici în Git

```sh
git status --short --untracked-files=all
git status --short --ignored
git check-ignore -v site/.env site/.venv/ frontend/node_modules/ frontend/dist/
git diff --check
```

Repository-ul are fișiere ale aplicației încă neadăugate. Verifică și include codul Flask și React, testele, lockfile-ul npm, SQL-ul necesar și `render.yaml`. Exclude `.env` și variațiile cu valori reale, URL-urile Neon, parolele, cheile, dump-urile, mediile virtuale, `node_modules` și `dist`. `site/.env.example` este un șablon fără secrete. Verifică și fișierele deja urmărite, mai ales SQL-ul de test și diagrama bazei. Regulile `.gitignore` se aplică fișierelor neurmărite. Dacă descoperi o credențială comisă anterior, rotește-o înainte de publicare și tratează separat istoricul Git.

După ce examinezi fișierele, din rădăcina repository-ului:

```sh
git add -- .gitignore AGENTS.md README.md 'Porneste Fitness Manager.command' frontend site database docs integrations render.yaml
git diff --cached --name-status
git diff --cached --check
git diff --cached
git commit -m "Pregătește FitnessManagerBD2 pentru Render și Neon"
git push -u origin main
```

Comanda de push presupune că `origin` este repository-ul ales și ramura este `main`. Verifică destinația cu `git remote -v` înainte de push.

## 3. Creează serviciul Render

După push, în Render alege **New → Blueprint**, selectează repository-ul și ramura publicată. Render citește `render.yaml` și îți cere `DATABASE_URL`. Lipește URL-ul direct Neon, inclusiv parametrii returnați de Neon. Render generează `SECRET_KEY`. Blueprint-ul alege Frankfurt și planul Free pentru demonstrație, cu actualizări automate din Git dezactivate. Confirmarea creării pornește primul deployment. [Documentația Render Blueprints](https://render.com/docs/infrastructure-as-code)

Pentru configurarea manuală prin **New → Web Service**, folosește următoarele valori:

| Setare | Valoare |
| --- | --- |
| Runtime | Python |
| Region | Frankfurt |
| Root Directory | Gol, pentru rădăcina repository-ului |
| Build Command | `python -m pip install -r site/requirements.txt && npm ci --include=dev --prefix frontend && npm run build --prefix frontend` |
| Start Command | `gunicorn --chdir site --bind "0.0.0.0:$PORT" --workers 2 app:app` |
| Health Check Path | `/interfata/` |
| Auto-Deploy | Off |
| `PYTHON_VERSION` | `3.13.18` |
| `NODE_VERSION` | `22.x` |
| `FITNESS_PRODUCTION` | `1` |
| `TZ` | `Europe/Bucharest` |
| `DATABASE_URL` | URL-ul direct din dialogul Neon Connect, introdus ca secret |
| `SECRET_KEY` | Cheie aleatorie stabilă, generată cu `site/.venv/bin/python -c 'import secrets; print(secrets.token_hex(32))'` |

Render furnizează `PORT` și redirecționează HTTP către HTTPS. Flask recunoaște schema originală prin `X-Forwarded-Proto`, păstrează CSRF și folosește cookie-uri `Secure`, `HttpOnly`, `SameSite=Lax`, plus `DEBUG=False`. Conexiunile Neon verifică certificatul și hostname-ul prin `verify-full` și cer channel binding. Serverul și sesiunile SQL folosesc `Europe/Bucharest` pentru orele și datele sălii. Build-ul și pornirea nu rulează SQL de inițializare. Health check-ul verifică servirea paginii React. Verifică și login-ul pentru a confirma conexiunea Neon. [Documentația Render pentru TLS](https://render.com/docs/tls)

## 4. Creează conturile ANTRENOR și MEMBRU

Intră la `/interfata/` cu `demo_admin`. În **Conturi → Cont antrenor**, alege **Creează profil nou**, introdu un nume fictiv, de exemplu Demo Antrenor, username `demo_antrenor`, email `demo-antrenor@example.com` și o parolă unică pe care o alegi tu. Repetă în **Conturi → Cont membru** cu `demo_membru` și `demo-membru@example.com`. Formularul creează profilul și contul activ într-o tranzacție și stochează numai hash-ul parolei. Păstrează accesul ADMIN pentru tine. Folosește conturile cu roluri limitate pentru prezentare.

### Populare completă a unei baze Neon goale

Dacă schema este deja instalată și tabelele aplicației sunt goale, poți crea dintr-o singură comandă cele trei conturi, trei membri, doi antrenori, patru clase viitoare, un tip de abonament, trei abonamente active și trei plăți fictive. Folosește procedura de mai jos înainte de crearea manuală a conturilor din pașii 1 și 4.

Din rădăcina repository-ului, în Terminal pe Mac cu zsh:

```zsh
(
  read -rs 'DATABASE_URL?Lipește URL-ul direct Neon și apasă Enter: '
  printf '\n'
  export DATABASE_URL
  site/.venv/bin/python -m database.seed_neon
)
```

Copiază URL-ul direct din dialogul **Connect** din Neon, cu **Connection pooling** dezactivat. Confirmă că numele bazei și hostname-ul afișate sunt cele ale bazei demonstrative. Scriptul cere câte o parolă cu tastare ascunsă pentru `demo_neon_admin`, `demo_neon_antrenor` și `demo_neon_membru`. Alege parole distincte de minimum 16 caractere.

Scriptul salvează datele într-o singură tranzacție. O rerulare recunoaște cele trei conturi prin username, adresă, rol și profil și se oprește fără să adauge date ori să reseteze parole. Dacă identificatorii au fost editați sau baza conține alte date, scriptul refuză popularea. Clasele și abonamentele sunt datate relativ la prima rulare. În logurile Render și în variabilele de mediu nu trebuie introduse parolele conturilor demo.

## 5. Verifică online cu date fictive

1. Deschide `http://<serviciu>.onrender.com/interfata/` și verifică redirecționarea la HTTPS. Confirmă că pagina se afișează și JS/CSS au status 200.
2. În DevTools → Network, verifică `GET /api/v1/session` cu răspuns 200 și cookie de sesiune `Secure`, `HttpOnly`, `SameSite=Lax`. Accesul anonim la `/api/v1/dashboard` trebuie să răspundă cu 401. Verifică un POST fără token CSRF numai în sesiune anonimă, cu câmpuri goale. Răspunsul așteptat este 400.
3. Autentifică-te separat cu fiecare cont, verifică meniul, reîncarcă o rută cu hash și testează logout. Ca MEMBRU, `/api/v1/conturi` trebuie să răspundă cu 403.
4. Ca ADMIN, creează un tip de abonament și o clasă viitoare pentru antrenorul demo. Ca MEMBRU, activează abonamentul, rezervă un loc, verifică programările proprii și creează un plan de antrenament. Ca ANTRENOR, verifică propriile clase, participanții și programările. Confirmă plățile simulate și descarcă CSV-ul ca ADMIN.
5. Verifică interfața pe telefon și consultă logurile Render pentru erori de pornire sau răspunsuri 503. Pentru un serviciu Free, prima accesare după inactivitate poate porni serviciul din nou. [Limitele planului Free Render](https://render.com/docs/free)

Suita locală se rulează cu `site/.venv/bin/python -m pytest site/tests -q` și `npm test --prefix frontend`. Testele Flask simulează baza de date, iar testele React simulează API-ul. Pentru utilizarea publică susținută rămâne de configurat limitarea încercărilor de autentificare și a înscrierilor publice.
