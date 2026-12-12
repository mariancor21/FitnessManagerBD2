# Fitness Manager — Baze de Date II

Aplicație pentru administrarea unei săli de fitness, cu frontend React/TypeScript, API Flask și PostgreSQL prin psycopg 3. Interfața Flask/Bootstrap existentă rămâne disponibilă. Are trei interfețe distincte: ADMIN pentru administrarea sălii, ANTRENOR pentru activitatea proprie și MEMBRU pentru abonamente, rezervări și programări personale.

Pentru instalarea online și configurarea conturilor demonstrative, urmează [ghidul Render și Neon](docs/DEPLOY_RENDER_NEON.md).

## Structură

```text
database/
  01_schema.sql
  02_indexuri.sql
  03_date_test.sql
  04_verificari.sql
  05_planuri_antrenament.sql
  06_verificare_email.sql  # înscriere, tokenuri și limite de cereri
docs/                    # diagrama ERD
site/
  app.py                 # punct de intrare Flask
  requirements.txt
  .env.example
  fitness_manager/
    __init__.py          # configurare, CSRF, tratarea erorilor
    db.py                # conexiune per cerere, închisă automat
    auth.py              # login, logout, verificarea rolurilor
    commands.py          # creare explicită de conturi
    accounts.py          # conturi MEMBRU/ANTRENOR create de ADMIN
    subscriptions.py     # catalog și alegerea abonamentelor
    staff.py             # CRUD antrenori, doar ADMIN
    activities.py        # clase, participanți, rezervări și programări
    finance.py           # plăți, rapoarte și export CSV
    views.py             # dashboard și membri
    templates/           # HTML/Jinja, dashboards/ și navigation/ separate pe roluri
    static/              # CSS și JavaScript
  tests/                 # teste izolate, fără baza reală
```

## Cont personal și e-mail

Un coleg poate crea un cont MEMBRU, confirma e-mailul și se poate conecta prin e-mail sau username. Extensia necesită migrarea 06 și un expeditor HTTPS configurat. [Configurare Google MailApp sau Resend, testare și publicare](docs/CONTURI_SI_EMAIL.md).

[Inventar, profil, înghețare directă și publicarea migrării 07](docs/EXTENSII_07.md)

## Materiale pentru predare

- [Documentația academică în Word](docs/Fitness_Manager_BDII.docx)
- [Prezentarea pentru profesor, 13 slide-uri editabile](docs/Fitness_Manager_BDII.pptx)
- [Scenariul de 8 minute și 30 de secunde și comenzile pentru repetiție](docs/SCENARIU_PREZENTARE.md)
- [Program de pornire cu PostgreSQL temporar și date fictive](docs/demonstratie_temporara.py)

## Schema existentă

[Etapa 1 BDII — modelul relațional, normalizarea și verificările SQL](docs/ETAPA_1_MODELARE.md) · [Diagrama ER cu 18 tabele](docs/model_relational.svg)

Schema de bază este în [`database/01_schema.sql`](database/01_schema.sql). Aplicația nu execută acest script, nu creează tabele și nu aplică migrări.

Schema de bază are 12 tabele: `membri`, `antrenori`, `roluri`, `specializari`, `tipuri_abonamente`, `abonamente`, `antrenori_specializari`, `clase_fitness`, `plati`, `programari_personale`, `rezervari_clase`, `utilizatori`. Migrarea [`05_planuri_antrenament.sql`](database/05_planuri_antrenament.sql) adaugă `planuri_antrenament` și `exercitii_plan`. Pentru o bază nouă sau o copie de test, aplică migrarea după schema de bază, cu un cont PostgreSQL care poate crea tabele în schema `public`.

Relațiile folosite: un membru are abonamente, rezervări și programări; abonamentele au tipuri și plăți; antrenorii conduc clase și programări și au specializări prin tabela de legătură. `utilizatori.id_rol` indică rolul, iar `id_membru` și `id_antrenor` sunt legături opționale unice către profil. Schema interzice asocierea simultană a ambelor profiluri. Aplicația impune suplimentar ca MEMBRU și ANTRENOR să aibă profilul corespunzător, iar ADMIN să nu aibă profil.

## Instalare locală

Necesită Python 3.11+ și o bază PostgreSQL 17 care conține deja schema. Din rădăcina repository-ului:

```bash
cd site
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -c 'import secrets; print(secrets.token_hex(32))'
```

Copiază cheia generată în `SECRET_KEY` din `site/.env`. Completează local `DATABASE_URL` folosind un utilizator PostgreSQL dedicat aplicației, fără drepturi de superuser sau de modificare a schemei. Format orientativ (valorile sunt substituenți, nu credențiale):

```dotenv
SECRET_KEY=<cheie-aleatoare-generata-local>
DATABASE_URL=postgresql://UTILIZATOR:PAROLA@localhost:5432/fitness_manager
SESSION_COOKIE_SECURE=false
```

Caracterele speciale din utilizator/parolă trebuie codificate URL. Pentru un server distant folosește TLS cu `sslmode=verify-full` și certificatul CA, conform configurației serverului. `.env` și mediul virtual sunt ignorate de Git. Nu publica date personale, dump-uri sau credențiale. Nu pune parole în comenzi ori în istoricul shell-ului.

Configurarea verifică existența URL-ului și o cheie de minimum 32 de caractere. Importarea aplicației și deschiderea paginii de login nu inițiază conexiuni la PostgreSQL. Cererile care necesită date folosesc conexiuni cu timeout; toate valorile introduse sunt parametri SQL.

## Pornire

După instalarea backend-ului și configurarea bazei de date, rulează din rădăcina unei clone curate:

```bash
npm ci --include=dev --prefix frontend
npm run build --prefix frontend
cd site
.venv/bin/python -m flask --app app run --host 127.0.0.1
```

Deschide <http://127.0.0.1:5000/interfata/> pentru React sau <http://127.0.0.1:5000/autentificare> pentru interfața Flask clasică. Autentificarea necesită un cont activ. Pe macOS, copiile care includ fișierul local `Porneste Fitness Manager.command` oferă și pornirea din Finder. Pentru prezentarea cu conturi fictive, urmează [scenariul demonstrației](docs/SCENARIU_PREZENTARE.md).

Serverul Flask este pentru dezvoltare locală. Pentru publicare sunt necesare server WSGI, HTTPS, `SESSION_COOKIE_SECURE=true`, protecție împotriva încercărilor repetate de autentificare la reverse proxy și configurarea drepturilor PostgreSQL. Configurația serviciului publicat este în [render.yaml](render.yaml). Bootstrap este încărcat de la jsDelivr cu verificare SRI; necesită internet, iar stilurile proprii sunt locale.

## Crearea explicită a unui cont — scrie în baza de date

**Nu rula comenzile următoare pe baza reală până nu aprobi modificarea ei.** Nu au fost executate automat. Recomandare: validează mai întâi pe o copie locală dedicată testării.

```bash
flask --app app create-user --username administrator --email administrator@example.com --role ADMIN
```

Parola se introduce ascuns, de două ori, și trebuie să aibă minimum 12 caractere. Comanda cere confirmare înainte de conectare/scriere. Creează rolul exact `ADMIN` dacă lipsește și apoi contul, într-o singură tranzacție. Parola este stocată exclusiv ca hash `scrypt` cu salt generat de Werkzeug. Nu actualizează și nu activează conturi existente.

Pentru celelalte roluri, înlocuiește ID-urile exemplificative cu ID-uri reale ale unor profiluri existente și fără cont asociat:

```bash
flask --app app create-user --username antrenor --email antrenor@example.com --role ANTRENOR --trainer-id 123
flask --app app create-user --username membru --email membru@example.com --role MEMBRU --member-id 456
```

Crearea unui membru prin CRUD nu creează automat un cont. Profilurile demonstrative deja legate de conturi inactive nu pot fi refolosite prin această comandă: constrângerile UNIQUE blochează asocierea. Folosește un profil nou, creat explicit, sau planifică separat o modificare aprobată. Rolurile `DEMO_BD2_*` și parolele marcaj din datele demonstrative nu sunt conturi utilizabile și nu sunt convertite automat.

## Conturi de antrenor și membru din interfață

După autentificare ca ADMIN, deschide **Conturi** și apasă **+ Cont membru** sau **+ Cont antrenor**:

1. Completează username, email, o parolă nouă de 12–256 de caractere și confirmarea parolei.
2. Selectează un profil existent fără cont sau lasă **Creează profil nou** și completează numele, prenumele și opțional telefonul.
3. Apasă **Creează contul**. Această acțiune salvează un cont activ în baza configurată și, dacă este cazul, profilul nou. Pentru un profil nou se folosește emailul contului și data implicită a înscrierii/angajării din PostgreSQL.
4. Deconectează-te și autentifică-te cu noul cont. Pentru a compara simultan rolurile, folosește o fereastră privată sau alt browser.

Profilul și contul se salvează într-o singură tranzacție: un conflict de username/email anulează și profilul nou. Parolele sunt hash-uite cu `scrypt`, nu sunt afișate în lista conturilor și nu sunt repopulate în formular la eroare.

În pagina publică, **Creează cont de membru** deschide înscrierea cu verificare prin e-mail. Administratorul creează conturile de antrenor din **Conturi**. Lista poate fi filtrată după rol, stare, username sau e-mail și arată când un membru așteaptă confirmarea adresei. Profilurile existente se asociază explicit de către administrator.

## Alegerea abonamentelor

Ca ADMIN, deschide **Abonamente**. Catalogul folosește direct `tipuri_abonamente`; nu se adaugă automat produse sau prețuri. Poți adăuga un tip prin **+ Tip de abonament**, completând denumirea, durata (1–3650 de zile), prețul în RON (minimum zero, maximum două zecimale) și descrierea opțională.

- **ADMIN:** alege un tip, membrul și data de început, bifează confirmarea și apasă **Activează abonamentul**.
- **MEMBRU:** vede același catalog, dar poate activa și consulta abonamente numai pentru propriul profil. Nu poate trimite un ID diferit de membru pentru a opera pe altcineva.
- **ANTRENOR:** nu are acces la gestionarea abonamentelor sau conturilor.

Activarea scrie un rând în `abonamente` cu status `ACTIV`. Data de început nu poate fi în trecut; data de sfârșit se calculează pe server ca `data_start + durata_zile`. Intervalul este **[început, sfârșit)**: data de început este inclusă, data de sfârșit este exclusă. Astfel, un abonament de o zi durează exact o zi și respectă cerința SQL `data_sfarsit > data_start`. Dashboard-ul folosește aceeași convenție. Abonamentele viitoare nu sunt numărate ca active înainte de începerea lor.

Aplicația blochează suprapunerea cu orice alt abonament cu status `ACTIV` al aceluiași membru. Rândul membrului este blocat în tranzacție pentru a serializa alegerile simultane făcute prin această aplicație. Două abonamente se pot succeda exact la data de sfârșit. Această regulă este aplicată de aplicație; alte instrumente care scriu direct în PostgreSQL nu sunt acoperite de ea. Prețul și durata nu sunt preluate din câmpuri ascunse trimise de browser.

**Activarea nu procesează și nu înregistrează o plată.** Formularul cere confirmarea explicită a acestui comportament. Ultimele 100 de abonamente sunt afișate pentru ADMIN, respectiv ultimele 100 proprii pentru MEMBRU. Starea `EXPIRAT` este derivată la afișare când perioada unui rând `ACTIV` s-a încheiat; pagina nu actualizează automat baza. ADMIN poate edita/șterge tipurile din catalog; un tip folosit de abonamente nu poate fi șters. Editarea duratei/prețului catalogului nu schimbă perioadele abonamentelor deja atribuite sau sumele plăților înregistrate. Istoricul abonamentelor nu se editează prin interfață.

Pentru a vedea modificările după actualizarea codului, oprește serverul cu Ctrl+C și pornește din nou `flask --app app run`. Nu trebuie schimbat sau copiat din nou fișierul `.env`.

## Pagini și permisiuni

| Pagină | ADMIN | ANTRENOR | MEMBRU |
| --- | --- | --- | --- |
| `/autentificare` | Login | Login | Login |
| `/` | Total membri, antrenori, abonamente active în interval și clase viitoare; înscrieri recente | Numărul propriilor clase și programări viitoare | Numărul propriilor abonamente active, rezervări confirmate și programări viitoare |
| `/membri` | Listare, căutare după nume/email, paginare de 20 | Interzis | Interzis |
| `/membri/nou` | Creare | Interzis | Interzis |
| `/membri/<id>/editare` | Actualizare | Interzis | Interzis |
| `/membri/<id>/stergere` | Confirmare GET și ștergere POST | Interzis | Interzis |
| `/conturi` | Lista conturilor (fără hash-uri) | Interzis | Interzis |
| `/conturi/nou/MEMBRU` și `/conturi/nou/ANTRENOR` | Creare profil și cont sau asociere la profil fără cont | Interzis | Interzis |
| `/abonamente` | Catalog și abonamentele membrilor | Interzis | Catalog și abonamente proprii |
| `/abonamente/alegere` | POST: activare pentru membrul ales | Interzis | POST: activare doar pentru sine |
| `/abonamente/tipuri/nou` | Adăugare tip de abonament | Interzis | Interzis |
| `/abonamente/tipuri/<id>/editare`, `/stergere` | Editare / ștergere protejată de relații | Interzis | Interzis |
| `/antrenori` și `/antrenori/nou` | Listare și creare, inclusiv salarii | Interzis | Interzis |
| `/antrenori/<id>/editare`, `/stergere` | Actualizare / ștergere protejată de relații | Interzis | Interzis |
| `/conturi/<id>/editare` | Username, email, activare/dezactivare conturi MEMBRU/ANTRENOR | Interzis | Interzis |
| `/clase` | Toate clasele | Numai clase proprii | Clase viitoare și rezervări proprii |
| `/clase/nou`, `/clase/<id>/editare`, `/stergere` | Gestionare clase | Interzis | Interzis |
| `/clase/<id>/participanti` | Participanții clasei | Numai la clasele proprii | Interzis |
| `/clase/<id>/rezervare` | Interzis | Interzis | POST: rezervare pentru sine |
| `/rezervari/<id>/anulare` | Interzis | Interzis | POST: anularea rezervării proprii viitoare |
| `/programari` | Toate programările | Numai programări proprii | Numai programări proprii |
| `/programari/nou` | Creare pentru un membru | Creare cu propriul profil de antrenor | Creare numai pentru sine |
| `/programari/<id>/status` | Finalizare/anulare | Finalizare/anulare numai pentru sine | Numai anulare proprie înainte de început |
| `/programul-meu` | Interzis | Clase și programări proprii, cronologic | Interzis |
| `/plati` | Toate plățile | Interzis | Numai plăți pentru propriile abonamente |
| `/rapoarte`, `/rapoarte/plati.csv` | Rapoarte și export CSV | Interzis | Interzis |
| `/deconectare` | POST | POST | POST |

CRUD folosește exact coloanele `membri`: `nume`, `prenume`, `email`, `telefon`, `data_nasterii`, `data_inscriere`. ID-ul identity este generat de PostgreSQL. Formularul verifică lungimile, emailul și datele calendaristice; data nașterii este opțională și nu poate depăși data înscrierii. Nu sunt acceptate date viitoare. Emailurile duplicate produc mesaj clar. Ștergerea nu folosește CASCADE: relațiile existente sunt păstrate și operația este refuzată dacă există dependențe.

Sesiunile semnate expiră după două ore de inactivitate. Parola nu este inclusă în cookie. Starea activă, rolul și profilul se recitesc din PostgreSQL la fiecare cerere autentificată. Formularele POST au protecție CSRF, ieșirea este POST, iar Jinja escapează conținutul afișat. Erorile de conexiune nu afișează credențiale sau mesaje SQL utilizatorului.

## Cele trei interfețe

**Autentificare:** pagina are trei carduri: Administrator, Antrenor și Membru. Selectarea dezvăluie formularul și personalizează prezentarea. Linkurile funcționează și fără JavaScript. Selecția `profil` este o preferință vizuală; backend-ul ignoră orice rol pretins de formular sau cookie și încarcă rolul real din PostgreSQL. De exemplu, selectarea Administrator cu credențiale MEMBRU deschide interfața MEMBRU, iar `/conturi` rămâne interzis.

**ADMIN:** dashboard cu indicatorii sălii, membri recenți și scurtături. Meniul oferă Membri, Antrenori, Conturi, Abonamente, Clase fitness, Programări, Plăți și Rapoarte. CRUD-ul antrenorilor include data angajării și salariul opțional, accesibile exclusiv ADMIN. Administrarea conturilor standard permite schimbarea username-ului/emailului și activarea/dezactivarea. Rolul și profilul nu se schimbă prin formular; conturile demonstrative și cele ADMIN nu se modifică aici. Dezactivarea revocă accesul sesiunii la următoarea cerere. Pagina de autentificare oferă resetare prin e-mail pentru adresele verificate.

**ANTRENOR:** dashboard în nuanțe albastre, cu indicatori proprii și următoarele clase. Programul meu reunește clasele și programările de astăzi înainte, ordonate cronologic. Clasele mele oferă lista participanților (nume, prenume, status), fără contactele sau profilurile complete ale membrilor. Programările mele permit anularea sau finalizarea propriilor sesiuni. Finalizarea este permisă numai după sfârșitul intervalului. Nu există acces la salarii, conturi, rapoarte, lista generală a membrilor sau datele altor antrenori.

**MEMBRU:** dashboard în nuanțe calde, cu abonamentul activ și data expirării, indicatori și programări viitoare. Poate alege abonamente, rezerva/anula locuri la clase, crea/anula programări personale și consulta propriile istorice de abonamente și plăți. Lista antrenorilor din formularul de programare conține doar ID, nume și prenume. Un ID de membru trimis manual în formular nu înlocuiește identitatea din sesiune. Rezervările și programările încheiate rămân în istoric.

## Reguli pentru clase și programări

- Clasele și programările noi trebuie să înceapă în viitor și să dureze 1–480 de minute. Capacitatea unei clase este între 1 și 10000.
- Nu pot exista intervale suprapuse pentru același antrenor sau pentru același membru. Intervalele sunt de tip [început, sfârșit), astfel încât sesiunile consecutive sunt permise.
- La creare se blochează rândurile membrului/antrenorului, iar la rezervare și clasa, pentru a proteja verificarea suprapunerilor și a locurilor în cererile simultane ale aplicației. Nu se adaugă trigger-e sau constrângeri noi în baza existentă; scrierile directe din alte instrumente nu sunt protejate de aceste reguli ale aplicației.
- Un membru nu poate rezerva de două ori aceeași clasă sau după începutul ei. O rezervare anulată poate fi refăcută pe același rând, respectând cheia UNIQUE existentă. Rezervarea este disponibilă și membrilor fără abonament activ.
- Anularea rezervărilor/programărilor proprii de către MEMBRU se face numai înainte de început. O programare finalizată/anulată nu se redeschide din interfață.
- Antrenorul atribuit unei clase existente se păstrează. O clasă cu rezervări neanulate nu poate fi mutată la alt interval și nu poate primi o capacitate mai mică decât numărul acestor rezervări. Clasele istorice nu se reprogramează în trecut; pentru un interval nou se creează o clasă separată.
- Ștergerea antrenorilor, claselor și tipurilor de abonament cere confirmare și este refuzată dacă există relații. Nu se folosește CASCADE. Programările se anulează, fără a șterge istoricul.

Orele sunt locale și coloanele existente sunt `timestamp` fără fus orar. Configurează sistemul pe care rulează Flask și sesiunea/serverul PostgreSQL cu același fus orar (de exemplu Europe/Bucharest). Această versiune nu convertește fusuri orare și nu modifică schema.

## Plăți și rapoarte

În React, membrul poate deschide **Plăți → Plată simulată** și trimite o plată pentru un abonament propriu eligibil, la prețul curent din catalog. Plata apare în așteptare, fără debitare. Administratorul apasă **Confirmă plata** în lista de plăți, iar suma intră în raport de la data confirmării. Fluxul folosește aceleași stări ca plățile înregistrate manual, așa că butonul de confirmare apare pentru toate plățile în așteptare. Folosește o bază separată cu date fictive la demonstrație.

Paginile folosesc înregistrările din `plati`. În interfața React, ADMIN poate înregistra manual o plată din **Plăți → Înregistrează plată**, cu abonament, sumă, dată, metodă și status. Nu există procesare cu cardul sau integrare bancară. Interfața Flask clasică păstrează listarea plăților. Rapoartele separă sumele pe status și numără ca încasări doar `EFECTUATA`. Raportul lunar afișează ultimele 24 de luni care au plăți efectuate. ADMIN poate descărca toate plățile în CSV cu separator `;` și marcaj UTF-8 pentru Excel; câmpurile care ar putea deveni formule sunt neutralizate. MEMBRU vede cel mult ultimele 200 de plăți asociate propriilor abonamente, ANTRENOR nu are acces la plăți sau export.

Listele noi afișează maximum 200 de rânduri (conturi/abonamente: 100); exportul CSV nu este limitat la rândurile paginii. Tabelele goale afișează mesaje și nu sunt completate automat cu date inventate.

## Planurile mele

În interfața React, membrul deschide **Planurile mele → Plan nou**, adaugă exerciții și le așază în ordinea dorită cu săgețile. Pentru fiecare exercițiu completează numele, seriile și repetările. Greutatea în kg și pauza în secunde sunt opționale. Membrul își poate deschide, edita sau șterge ulterior propriul plan.

## Demonstrație pentru predare

Pornește aplicația din Finder și folosește o bază separată cu date fictive pentru pașii care modifică datele. Pregătește câte un cont activ pentru fiecare rol și o clasă viitoare cu locuri disponibile.

1. **Administrator.** Arată lista de membri și rolurile din **Conturi**. Activează un abonament pentru membrul demonstrativ și înregistrează separat plata cu statusul `EFECTUATA`.
2. **Membru.** Intră cu acel cont, verifică propriul abonament și plata, apoi rezervă un loc din **Calendar** și programează o ședință individuală într-un interval liber.
3. **Antrenor.** Intră cu contul antrenorului asociat. Verifică membrul în lista de participanți la clasă și ședința individuală în agendă.
4. **Administrator.** Revino în **Rapoarte**, arată încasările și descarcă exportul CSV. Explică legătura dintre membru, abonament și plată.

## Verificare fără modificarea bazei reale

Din `site/`:

```bash
python -m pytest -q
```

Testele înlocuiesc conexiunea cu obiecte simulate: verifică login, conturi inactive/demonstrative, CSRF, accesul pe roluri, restrângerea indicatorilor la profil, SQL parametrizat, escaparea HTML, validarea formularelor, salvarea membrilor, conflictele de email, blocarea ștergerii cu relații, erorile de conexiune și comanda de creare a conturilor. Ele nu dovedesc integrarea cu o instanță PostgreSQL reală.

Testele pentru conturi și abonamente verifică și asocierea corectă a profilului, hash-ul parolei, anularea tranzacției la conflict, refuzul reutilizării profilurilor cu cont, izolarea istoricului unui membru, ignorarea unui ID de membru falsificat, calculul duratei pe server, blocarea suprapunerilor și validarea prețurilor. Orice tentativă de conectare reală din teste este blocată explicit.

După aprobarea folosirii unei baze de test, verificarea manuală este: creare cont ADMIN; login; creare membru; căutare; editare; ștergere membru fără relații; încercare de ștergere a unui membru cu relații; verificarea dashboard-urilor și a accesului refuzat pentru celelalte două roluri. Nu rula automat scripturile SQL pe baza reală.

Pentru noul flux, pe o bază de test aprobată:

1. Ca ADMIN, creează din Conturi un MEMBRU și un ANTRENOR cu profiluri noi, adaugă un tip de abonament și o clasă viitoare atribuită antrenorului. Nu sunt necesare date demonstrative sau conturi prestabilite.
2. Deschide o fereastră privată și intră ca MEMBRU, selectând intenționat cardul Administrator. Trebuie să apară dashboard-ul MEMBRU. Activează un abonament și verifică expirarea în dashboard, rezervă clasa și creează o programare în alt interval. Verifică istoricul; o activare nouă nu trebuie să apară ca plată.
3. Intră ca ANTRENOR într-un alt browser/profil. Verifică programul, clasa proprie și lista participanților. Poți anula o programare proprie; poți finaliza numai una al cărei interval s-a încheiat. Încearcă accesarea directă a `/conturi`, `/antrenori`, `/plati` și `/rapoarte`: trebuie să primești 403.
4. Ca MEMBRU, verifică anularea rezervării și a unei programări viitoare. Încercarea de a modifica o rezervare/programare a altui profil trebuie să primească 404. Nu trebuie afișate datele acelui profil.
5. Ca ADMIN, verifică listele, editarea unui tip de abonament, dezactivarea unui cont și descărcarea CSV din Rapoarte. Dezactivarea trebuie să blocheze sesiunea deja deschisă la următoarea cerere.

Testele automate acoperă matricea de acces GET/POST pe cele trei roluri, rolul real după selectarea unui card diferit, izolarea interogărilor, protecția CSRF, rezervări fără locuri/duplicate, suprapuneri, tranziții de status, refuzul operațiilor pe alte profiluri, protejarea relațiilor și exportul CSV. Folosesc conexiuni simulate; nu demonstrează comportamentul concurent pe un server PostgreSQL real și nu înlocuiesc verificarea vizuală în browser. Nici testele, nici importarea aplicației nu populează baza reală.

## Etapa 4 BDII — indexuri și performanță

Studiul compară istoricul abonamentelor și încasările lunare pe 288.000 de abonamente și 288.000 de plăți fictive. Experimentul pornește un cluster PostgreSQL temporar și se reproduce independent de aplicație și Neon.

- [Raport academic, rezultate și instrucțiuni](docs/ETAPA_4_PERFORMANTA.md)
- [Planurile EXPLAIN ANALYZE în format JSON](docs/dovezi/etapa4_planuri.json)
- [Scripturile SQL și programul de reproducere](database/benchmark/)

## Etape următoare

Testele de încărcare concurentă și exporturile PDF/Excel sunt posibile extinderi. Proiectul livrat exportă rapoartele în CSV.

## Calendar interactiv

Accesibil din meniul Calendar, la `/calendar`, pentru toate cele trei roluri. Navigarea între luni și selectarea zilei funcționează și fără JavaScript. Pe mobil, grila se derulează orizontal; detaliile zilei apar dedesubt.

- MEMBRU vede clasele și propriile programări, poate rezerva o clasă și poate crea o programare cu un antrenor. Rezervările sale confirmate sunt marcate în calendar.
- ANTRENOR vede numai propriile clase și programări. Poate crea o programare pentru un membru, exclusiv cu el însuși ca antrenor. Lista de selecție conține numai numele membrilor, fără date de contact.
- ADMIN vede clasele și programările sălii.

Butonul de programare precompletează ziua selectată la ora 09:00; ora poate fi schimbată înainte de salvare. Programările anulate/finalizate nu apar în calendar. Se folosesc orele locale ale sălii din România, conform coloanelor timestamp existente. Salvarea verifică în backend capacitatea, duplicatele și suprapunerile, folosind regulile tranzacționale existente.

Nu este necesară modificarea bazei de date: calendarul folosește `clase_fitness`, `programari_personale` și `rezervari_clase`, plus profilurile existente. Calendarul nu include disponibilitate recurentă, concedii sau rezervări provizorii; acestea ar necesita cerințe și eventual migrări separate.

## Frontend React conectat la PostgreSQL prin Flask

Interfața din [`frontend/`](frontend/README.md) folosește `/api/v1`, sesiunea Flask și CSRF. Include dashboard real, grafice Recharts, căutare și filtrare membri, istoric, formulare pentru membri/antrenori/conturi/clase, specializări, abonamente, evidență plăți, calendar, rezervări, programări, rapoarte și exporturi CSV. Notificările din aplicație sunt calculate din expirări și programări, fără tabele noi.

Urmează pașii din secțiunea Pornire. Pentru un cont real de membru, autentifică-te ca ADMIN și deschide **Conturi → Cont membru**. Crearea unui profil prin pagina Membri nu creează automat accesul. Datele demonstrative și alegerea rolului din prototip nu mai sunt folosite.

Validare istorică înainte de etapa 6: 344 teste Flask cu PostgreSQL simulat și 8 teste React cu API simulat. Interogările principale de citire au fost executate separat pe PostgreSQL local, în tranzacții read-only; login-ul cu parole reale, scrierile și concurența nu au fost verificate pe baza reală. Nu s-au schimbat schema sau datele existente în timpul verificărilor. Verificarea vizuală rămâne necesară. Detalii de pornire, limite și compatibilitate în README-ul frontend-ului.
