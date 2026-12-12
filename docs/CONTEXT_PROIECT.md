# Context de continuare — FitnessManagerBD2

Ultima actualizare: 12 decembrie 2026. Acesta este un rezumat al deciziilor și stării proiectului, nu o copie integrală a conversației. Verifică fișierele și rezultatele curente înainte de modificări.

## Extensia 07 — 12 decembrie 2026

Versiunea locală conține 18 tabele și 18 FK. Inventarul urmărește cantitățile și mentenanța. Membrul poate activa singur 1–5 zile de freeze din profil, implicit azi pentru o zi. Vechimea pornește din înscriere, iar durata abonamentelor cu plată exclude prelungirile. ADMIN vede istoricul și ANTRENOR poate consulta inventarul. Word, PowerPoint și diagrama ER prezintă schema de după 07. [Implementare, limite și publicare](EXTENSII_07.md).

Conform titularului, Neon production are deja migrarea 06 și Render are variabilele de e-mail. Verificarea pentru 07 a folosit doar clustere temporare și un expeditor simulat. Au trecut 358 de teste Flask, 20 React, 10 de integrare și build-ul React. Rezultatele etapelor anterioare descriu versiunile de la datele respective.

## Înscriere publică și verificarea e-mailului — 11 decembrie 2026

Versiunea locală oferă înregistrare publică exclusiv ca MEMBRU, confirmarea și retrimiterea prin e-mail, autentificare prin e-mail sau username și resetarea parolei. Conturile administrate își păstrează accesul. Pentru recuperare prin e-mail, titularul unei adrese istorice o verifică folosind parola existentă. Migrarea 06 adaugă starea de verificare și un tabel tehnic pentru limitele de cereri. Documentația academică de mai jos descrie versiunea cu cele 14 tabele de domeniu.

Au trecut 358 de teste Flask cu baza simulată, 18 teste React și 6 teste de integrare pe PostgreSQL 17.11 temporar. Build-ul de producție React a trecut. În Firefox s-au verificat înscrierea, confirmarea, loginul prin e-mail, recuperarea și loginul prin username cu noua parolă, cu transportul de e-mail simulat. Contractul Google a fost executat în Node cu serviciile Apps Script simulate. Furnizorii, credențialele și livrarea în inbox se verifică după aprobarea configurării online. [Instrucțiuni, limite și ordinea publicării](CONTURI_SI_EMAIL.md).

## Etapa academică 1 — 10 decembrie 2026

[Modelul bazei de date](ETAPA_1_MODELARE.md) și [diagrama ER](model_relational.svg) corespund celor 14 tabele și 15 FK din scripturile 01 și 05. Verificatorul 04 acoperă toate tabelele. Executate pe un cluster PostgreSQL 17.11 izolat: verificatorul, cele patru exemple SQL și 21 de cereri GET prin Flask. Suita unitară Flask a trecut cu 359 de teste. Schema aplicației nu a necesitat modificări.

## Etapa academică 4 — 10 decembrie 2026

Benchmark PostgreSQL 17.11 finalizat pe două interogări extrase din API. Clusterul temporar folosește exclusiv date fictive. Indexul candidat pentru plăți există doar în experiment. [Raportul academic](ETAPA_4_PERFORMANTA.md) include metodologia și comenzile, iar [fișierul de dovezi](dovezi/etapa4_planuri.json) păstrează măsurătorile. Testele de regresie au trecut: 359 Flask cu baza simulată și 15 React cu API simulat.

## Etapa academică 6 — 10 decembrie 2026

[Documentația Word](Fitness_Manager_BDII.docx) și [prezentarea PowerPoint cu 12 slide-uri](Fitness_Manager_BDII.pptx) includ diagrama celor 14 tabele, rezultatele SQL, măsurătorile arhivate și trei capturi din Firefox. [Scenariul de susținere](SCENARIU_PREZENTARE.md) descrie pregătirea și pașii verificați cu [programul pentru demonstrația temporară](demonstratie_temporara.py).

Au trecut 359 de teste Flask cu baza simulată și 15 teste React. Într-o clonă curată a versiunii publice `0db3222` au fost verificate instalarea, build-ul și servirea interfeței React prin Flask. Pe PostgreSQL temporar cu date fictive au fost confirmate cele trei autentificări, CRUD-ul unui plan, rezervarea unei clase, programarea personală, raportul și cele două exporturi CSV. Scrierile au fost verificate prin API. În baza locală existentă, citită în regim READ ONLY, nu exista o clasă viitoare cu loc liber. Pagina publică Render a răspuns HTTP 200. Autentificările și disponibilitatea datelor din Neon pentru demonstrație rămân neverificate. Materialele noi sunt disponibile în pachetul local. Cele două limite React privind răspunsul API invalid și data din calendar sunt descrise separat în scenariu.

Secțiunile din noiembrie redau starea istorică a etapelor respective.

## Scop și decizii

Platformă web pentru administrarea unei săli de fitness, proiect de Baze de Date II. Utilizatorul dorește o aplicație reală, modernă și responsive. Aplicația rulează local pe Mac; nu a fost publicată online în această conversație.

Se păstrează funcționalitățile și datele existente. Migrarea schemei trebuie să fie separată și nedistructivă. Utilizatorul a renunțat explicit la QR, card de membru și istoric de acces.

## Structură și pornire

- `site/app.py`: punctul de intrare; `site/fitness_manager/`: aplicație Flask modulară, template-uri și fișiere statice.
- PostgreSQL local verificat: versiunea 17.11, 12 tabele publice. Schema de referință: `database/01_schema.sql`.
- Mediul virtual este `site/.venv`; configurarea locală este în `site/.env`, ignorat de Git. Nu publica secretele.
- `Porneste Fitness Manager.command`: dublu clic în Finder pornește site-ul și browserul pe un port liber. Fereastra Terminal trebuie păstrată deschisă; Ctrl+C oprește serverul. Baza PostgreSQL trebuie să fie pornită.

## Ce există

- Autentificare și dashboard-uri distincte ADMIN, ANTRENOR și MEMBRU; rolul este încărcat din PostgreSQL la fiecare cerere.
- Administrarea membrilor, conturilor, antrenorilor, catalogului de abonamente și claselor.
- Abonamente fără perioade active suprapuse; activarea unui abonament nu înregistrează automat o plată.
- Rezervări de clase cu verificarea capacității, duplicatelor și suprapunerilor; anulări și programări personale cu verificarea disponibilității membrului/antrenorului.
- Istoricul plăților și rapoarte administrative, inclusiv export CSV. Înregistrarea plăților din interfață și PDF-ul nu sunt implementate.
- Alerte în dashboard pentru abonamente active care expiră în 1–7 zile: ADMIN vede primele 10 global, MEMBRU numai propriile abonamente, ANTRENOR nu primește aceste date. Data de sfârșit este exclusivă.
- Calendar lunar la `/calendar`: navigare între luni, selectarea unei zile, detalii și acces la programare; funcționează fără JavaScript. Pe mobil, grila compactă afișează numărul activităților, iar detaliile rămân în secțiunea zilei selectate; pe desktop se păstrează previzualizările.
- Adaptări pentru telefon la lățimi de maximum 760px: meniu pliabil pentru toate rolurile, butoane de minimum 44px, câmpuri cu font de 16px, acțiuni și texte care se încadrează pe ecrane înguste. Fără JavaScript, meniul rămâne vizibil. Tabelele păstrează derularea proprie; JavaScript adaugă acces din tastatură și etichetă pentru regiunea derulabilă.
- MEMBRU vede clasele și propriile programări, poate rezerva din calendar; rezervările proprii sunt marcate.
- ANTRENOR vede numai propriile clase și programări. Poate crea o ședință pentru un membru, însă ID-ul antrenorului este fixat în backend la profilul său, indiferent de formular.
- ADMIN vede calendarul sălii. Ziua selectată precompletează programarea la 09:00, cu oră editabilă. Programările anulate/finalizate nu apar în calendar.

## Validare și limite

Ultima suită completă: **271 de teste trecute**, comanda `site/.venv/bin/python -m pytest site/tests -q`.

Testele simulează conexiunile PostgreSQL și verifică permisiuni, izolarea datelor, calendarul, CSRF și regulile aplicației. Nu sunt teste reale de concurență. Structura bazei locale a fost verificată doar prin citire; implementările de alerte/calendar nu au necesitat migrări și nu au modificat datele existente. Verificarea vizuală a calendarului în browser rămâne de făcut.

După adaptările mobile, suita a fost rerulată: **271 de teste trecute**. `node --check` a validat sintaxa JavaScript; o verificare cu DOM simulat a confirmat deschiderea meniului, închiderea cu Escape și schimbarea între mobil și desktop. Aceste verificări nu reprezintă validare vizuală. Nu au fost adăugate dependențe și nu au fost accesate sau modificate datele PostgreSQL. Rămân verificările în browser și pe telefoane reale (320–430px, tabletă și desktop), inclusiv tastatura virtuală, meniul pentru fiecare rol, tabelele și calendarul. PWA și publicarea online nu sunt implementate în această etapă.

În ultima verificare Git, multe fișiere ale aplicației și documentației erau încă neadăugate (`??`). Nu presupune că au fost comise sau salvate pe un server Git. Nu a fost creat un commit în această conversație.

## Lucrări rămase, fără autorizare automată de implementare

1. Verificare vizuală a calendarului și a fluxurilor pentru fiecare rol, inclusiv pe mobil.
2. Înregistrarea plăților din interfață, validări și păstrarea prețului istoric, dacă se modifică modelul.
3. Rapoarte PDF și filtre de perioadă pentru exporturi.
4. Finisarea designului și accesibilității; eventual calendar săptămânal și filtre suplimentare.
5. Teste de integrare/concurență pe o bază separată de test.

Detaliile etapelor sunt în `docs/PLAN_DEZVOLTARE.md`; instrucțiunile de instalare și folosire sunt în `README.md`. Continuă de la noua cerere a utilizatorului, fără a porni automat toate lucrările de mai sus.

## Frontend separat — etapa demonstrativă, 4 noiembrie 2026

Creat `frontend/` cu React 18, TypeScript, Vite 6.4.5, Tailwind CSS 3, componente shadcn/ui adaptate local (Button/Input/Card/Sheet), Radix Dialog și Lucide React. Configurație shadcn în `components.json`, dependențe fixate prin `package-lock.json`. Nu se folosește pluginul Sites: este dezvoltarea locală a proiectului existent.

Include login simulat cu câmpuri demonstrative read-only, alegerea ADMIN/ANTRENOR/MEMBRU, sidebar și dashboard pe roluri, meniu mobil cu focus/Escape gestionate de Radix, light/dark mode cu preferință locală, grafic cu selector săptămână/lună, căutare în lista fictivă de membri, agendă și catalog demonstrativ. Bannerul permanent semnalează datele fictive. Rolurile demo nu sunt control de acces backend. Login-ul nu persistă după refresh. Tema este singura preferință salvată local.

Flask, autentificarea backend, regulile și PostgreSQL nu au fost modificate. Frontend-ul nu are conexiune API, nu citește `.env` Flask și nu transmite credențiale. Datele sunt fictive pentru noiembrie 2026. Nu există operații reale de rezervare, activare sau plată.

Verificări executate pe macOS Big Sur 11.7.11, Node.js 22.23.4, npm 10.9.9:
- `npm run build --prefix frontend`: TypeScript și build Vite reușite; țintă Safari 14.
- `npm test --prefix frontend`: 4 teste React în jsdom trecute (explorare/ieșire, filtrare, navigare pe rol, temă, grafic și catalog).
- `site/.venv/bin/python -m pytest site/tests -q`: 271 teste trecute, cu PostgreSQL simulat.
- Nu s-a folosit Playwright și nu s-a efectuat verificare vizuală. Compilarea nu garantează afișarea pe toate dispozitivele sau browserele vechi.

Pornire: `cd frontend`, `npm ci`, `npm run dev`, apoi http://127.0.0.1:5173. Flask se pornește independent ca înainte. README-ul frontend-ului descrie verificarea și limitele.

Rămân: verificare manuală responsive/accesibilitate; contract API JSON și sesiune Flask + CSRF; conectarea progresivă a modulelor, cu păstrarea verificărilor backend și a paginilor Flask pe durata tranziției. Nu sunt necesare migrări PostgreSQL pentru prototip. API-ul, router-ul cu URL-uri și autentificarea reală în React nu sunt implementate în această etapă.

## Pornire unificată din Finder — 4 noiembrie 2026

`Porneste Fitness Manager.command` verifică Node/npm și dependențele locale, compilează React cu baza `/interfata/` și îl servește prin Flask pe un port liber. Browserul deschide demonstrația React; Terminalul afișează și URL-ul `/autentificare` pentru conturile reale Flask. Ctrl+C oprește serverul. React rămâne demonstrativ, fără API: Membru > Explorează nu necesită credențiale. Pentru un cont real, ADMIN creează contul din Conturi > + Cont membru, apoi utilizatorul se autentifică în Flask. Nu sunt create conturi automat și nu se modifică schema sau datele prin pornire.

Validare pornire unificată: sintaxă Bash validă, build React reușit, 4 teste React și 271 teste Flask trecute (PostgreSQL simulat). Codul Python al launcher-ului a fost verificat cu server/browser simulate și client Flask: index React, JS/CSS și login răspund 200; resursa inexistentă răspunde 404. Deschiderea efectivă prin Finder/browser nu a fost verificată vizual.

## Integrare React–Flask–PostgreSQL — 4 noiembrie 2026

Această secțiune înlocuiește starea demonstrativă descrisă mai sus. React nu mai folosește datele fictive sau alegerea manuală a rolului. Nu s-au schimbat schema ori datele bazei în timpul implementării/verificărilor; nu s-au creat conturi automat.

### Implementat

- API `/api/v1` cu sesiunea Flask existentă, CSRF prin `X-CSRFToken`, JSON cu date ISO și sume Decimal ca șiruri, erori JSON 400/401/403/404/405/413/422/503. Rolul și profilul sunt încărcate din PostgreSQL la fiecare cerere. Parolele/hash-urile nu sunt returnate în JSON.
- Operațiile existente sunt expuse prin adaptoare explicite către aceleași funcții Flask. `responses.py` returnează contextul JSON pentru API și păstrează Jinja pentru paginile clasice; nu s-au copiat regulile de rezervare/abonamente/programări. Răspunsurile de redirecționare ale formularelor sunt convertite în rezultate JSON cu mesaje, iar refuzurile sunt 422.
- Autentificare React reală, restaurare sesiune, logout, meniu pe rol, URL-uri cu hash (păstrate la refresh/Back), light/dark și meniu mobil Radix. În localStorage se salvează numai tema.
- Dashboard pe rol cu date reale. ADMIN vede membri înscriși, abonamente active, încasări în luna curentă și clase viitoare. Grafice Recharts 3: încasări și înscrieri pe ultimele 12 luni, inclusiv luni cu zero, tabele accesibile cu valorile. Motion 12 pentru tranziții discrete, cu preferința de mișcare redusă respectată. Graficele sunt încărcate separat.
- Membri: căutare SQL parametrizată/literală, filtru cu/fără abonament activ, paginare de 20, adăugare/editare și istoric ADMIN cu abonamente, plăți, rezervări și programări. Fără istoric de acces fizic.
- Antrenori: profiluri administrate de ADMIN, adăugarea specializărilor în catalog și asocierea lor la antrenori în tabelele existente. ANTRENOR poate vizualiza numai specializările proprii. Programări personale pe rol.
- Abonamente: catalog, adăugare/editare tipuri, activare proprie pentru MEMBRU sau pentru membrul ales de ADMIN, status afișat/expirări. ADMIN poate suspenda, reactiva sau anula; reactivarea verifică suprapunerile sub blocare pe membru. Anularea/expirarea nu se redeschid prin acest endpoint, suspendarea nu prelungește perioada și istoricul plăților nu este șters.
- Plăți: listare ADMIN/MEMBRU și formular nou ADMIN pentru înregistrare manuală, sumă Decimal validată, dată fără fus/cel târziu acum, metodă/status din enum și confirmare. Blocare pe abonament și refuzul unei plăți identice (același abonament, sumă, timestamp, metodă, status). Fără procesare bancară. Activarea abonamentului rămâne separată de plată. Nu există preț contractual istoric nou în schema abonamentelor; suma plății este salvată independent de catalog.
- Clase/calendar: date reale, locuri disponibile, rezervări și anulări, participanți pe clasele permise, creare/editare clase ADMIN și programări personale pentru toate rolurile, folosind capacitatea/suprapunerile și blocările existente. API-ul rezervărilor include ID-ul clasei pentru identificarea rezervării proprii.
- Rapoarte ADMIN: încasări lunare din plăți EFECTUATA, înscrieri și totalul profilurilor existente până la lună, export CSV plăți și statistici. Totalul istoric nu reconstruiește membri șterși anterior. PDF nu este implementat.
- Notificări în aplicație: abonamente active care expiră în 1–7 zile și programări personale viitoare în 7 zile; filtrare SQL după rol/proprietar, maximum 20 pe categorie. Fără email/push, persistență sau marcaj citit/necitit.

### Pornire și compatibilitate

`Porneste Fitness Manager.command` compilează și deschide `/interfata/` pe același server Flask cu API-ul; rutele statice sunt acum în aplicație, nu în launcher. Terminalul afișează și `/autentificare` pentru paginile clasice. Oprește serverul anterior și repornește scriptul după modificări. Autentificarea necesită un cont activ cu parolă reală. ADMIN creează contul de membru din Conturi > Cont membru; crearea numai a profilului nu creează cont.

În dezvoltare: Flask pe 127.0.0.1:5000 și Vite pe 127.0.0.1:5173/interfata/, cu proxy `/api`. Vite 6/Tailwind 3 păstrate pentru Big Sur; build Safari 14. Node 22.23.4/npm 10.9.9/macOS 11.7.11 Intel. Adăugate Motion 12.43.0, Recharts 3.10.1 și react-is 18.3.1. Actualizat Vitest la 4.1.12 compatibil cu Vite 6 și adăugată explicit dependența peer Testing Library DOM. `npm ls --depth=0` valid; ultima instalare/audit raportează zero vulnerabilități cunoscute. Nu s-a făcut upgrade la Vite 7/8 sau Tailwind 4.

### Verificare și limite

Suita existentă și noile teste API acoperă 344 teste Flask cu PostgreSQL simulat (73 API), plus 8 teste React cu API simulat în jsdom. Build TypeScript/Vite și sintaxa Bash validate.

Separat, interogările GET principale au fost executate pe PostgreSQL local în conexiuni cu `default_transaction_read_only=on`, verificând și `SHOW transaction_read_only`. Au trecut dashboard/calendar/clase/programări/notificări pe toate rolurile, abonamente/plăți pe ADMIN/MEMBRU, membri/antrenori/istoric/specializări/rapoarte/conturi/opțiuni plată pe ADMIN. Rolurile au fost injectate numai în contextul local de verificare folosind ID-uri existente, fără salvarea sesiunilor în server: aceasta nu este validare a login-ului cu parole reale. Nu s-au afișat date personale și nu s-au executat POST-uri pe baza reală.

Rămân verificările vizuale și de accesibilitate în browser/pe dispozitive, login-ul cu credențiale reale și testarea scrierilor/concurenței pe o bază separată. Extinderile precum notificări persistente, preț contractual istoric, audit financiar sau PDF se planifică separat; orice schimbare de schemă cere aprobare.

Rezultat final verificat al acestei etape: `site/.venv/bin/python -m pytest site/tests -q` — **344 passed**; `npm test --prefix frontend` — **8 passed**; build TypeScript/Vite reușit, cu grafice în pachet separat. Sintaxa Bash validă. Codul Python al launcher-ului a fost executat cu server/browser simulate, verificând cu clientul Flask indexul React, JS/CSS, sesiunea anonimă, refuzul 401 pentru dashboard fără login, login-ul HTML și 404 pentru resurse inexistente. Nu reprezintă deschidere efectivă prin Finder sau verificare vizuală.

## Încheierea sesiunii — 4 noiembrie 2026

Utilizatorul a cerut oprirea lucrului pentru această seară și păstrarea contextului pentru revenire. Nu începe automat alte implementări sau publicarea la reluare; citește acest document și cererea nouă.

Ultima discuție: accesul altor persoane printr-un link. Au fost explicate două variante: tunel temporar Cloudflare pentru prezentare (Mac-ul, Flask și PostgreSQL trebuie să rămână pornite) sau găzduire permanentă pentru Flask și PostgreSQL, de exemplu Render (independentă de Mac). Nu a fost aleasă o variantă, nu s-a configurat tunel, hosting sau domeniu și nu există un link public creat în această sesiune. Pentru demonstrații s-a recomandat o copie cu date de test; accesul la aplicația conectată la baza actuală ar permite operațiile autorizate ale conturilor în acea bază.

Publicarea permanentă necesită pregătirea serverului WSGI, HTTPS/cookie-uri securizate, limitarea încercărilor de login, secrete în mediul de găzduire și transferul unei copii a bazei, cu păstrarea originalului local. Aceste operații sunt doar discutate, nu executate și nu autorizate automat. Nu s-au salvat parole, conținutul `.env` sau date personale în documentație.

La revenire: aplicația se pornește prin `Porneste Fitness Manager.command`, cu autentificare reală și rol identificat din cont. Pentru cont de membru: ADMIN > Conturi > Cont membru, apoi logout și autentificare cu acel cont. Starea verificată este integrarea locală descrisă mai sus; verificările vizuale, login-ul cu parole reale și scrierile pe o bază separată rămân de făcut. Nu s-a creat un commit sau un backup extern în această sesiune; contextul este salvat în fișierele locale ale proiectului.

## Înscriere publică a membrilor cu aprobare

Pagina React de autentificare permite trimiterea unei cereri de înscriere. API-ul `POST /api/v1/inscriere` cere CSRF și creează tranzacțional un profil de membru și un cont `MEMBRU` inactiv, cu parola stocată ca hash. Adresele existente în conturi sau profiluri de membri sunt verificate fără diferențiere între majuscule și minuscule. Pentru un profil existent, asocierea contului se face în continuare de către administrator.

ADMIN aprobă accesul prin **Conturi → Editează → Cont activ → Salvează**. Schema existentă reprezintă cererile prin conturi inactive, cu aceeași stare afișată ca pentru conturile dezactivate. Înscrierea este disponibilă în React. Implementarea nu a necesitat migrare și verificările automate nu scriu în baza reală. Verificarea în browser și aprobarea cap-coadă pe o bază separată rămân de făcut.

Verificări: 347 teste Flask cu PostgreSQL simulat, 9 teste React cu API simulat și build TypeScript/Vite reușit.

## Înscrierea antrenorilor și filtrarea conturilor

Pagina React oferă și **Creează cont de antrenor**. API-ul `POST /api/v1/inscriere/antrenor` aplică aceleași validări și creează un profil de antrenor și un cont `ANTRENOR` inactiv. Administratorul activează contul din **Conturi → Editează → Cont activ → Salvează**.

Lista React filtrează în SQL după rol, stare, username sau email și afișează 20 de conturi pe pagină, cele mai noi primele. Filtrele sunt păstrate la revenirea din formularul de editare. Starea **Inactiv** include atât înscrierile noi, cât și conturile dezactivate anterior. Nu a fost necesară o migrare.

Verificări: 349 teste Flask cu PostgreSQL simulat, 11 teste React cu API simulat și build TypeScript/Vite reușit. Verificarea vizuală și aprobarea cap-coadă pe o bază separată rămân de făcut.

### Activare din lista de conturi

În React, ADMIN poate selecta **Inactive**, căuta după username sau email și apăsa **Activează** direct în dreptul unui cont de membru sau antrenor. După activare se reîncarcă lista cu filtrele curente. Endpointul `POST /api/v1/conturi/<id>/activare` verifică rolul ADMIN și CSRF și actualizează numai starea contului. Nu sunt necesare schimbări în schema PostgreSQL.

Verificări: 352 teste Flask cu PostgreSQL simulat, 12 teste React cu API simulat și build TypeScript/Vite reușit.

## Plată simulată din contul membrului

În React, membrul vede în **Plăți → Plată simulată** abonamentele proprii cu status activ, data de sfârșit în viitor și preț pozitiv, fără plată în așteptare ori efectuată. Serverul verifică proprietarul în SQL, blochează abonamentul în tranzacție, recitește prețul din catalog și creează o plată `CARD / IN_ASTEPTARE`. Administratorul poate confirma o plată în așteptare din listă, trecând-o la `EFECTUATA` la data confirmării. Rapoartele existente includ plata după confirmare.

Fluxul nu debitează bani și nu schimbă schema. Plățile simulate și cele manuale folosesc același tabel și aceleași stări, astfel încât confirmarea este disponibilă și pentru plățile manuale în așteptare. Demonstrația cu scrieri rămâne de verificat pe o bază separată.

Verificări: 359 teste Flask cu PostgreSQL simulat, 14 teste React cu API simulat și build TypeScript/Vite reușit.

## Planuri de antrenament personale

MEMBRU are în React pagina **Planurile mele**, cu creare, editare, reordonare și ștergere cu confirmare. Fiecare exercițiu are un nume introdus liber, serii, repetări și câmpuri opționale pentru greutate și pauză. Limita este de 40 de exerciții per plan. API-ul filtrează planurile după membrul din sesiune, iar actualizarea planului și a exercițiilor este tranzacțională.

Migrarea `database/05_planuri_antrenament.sql` a adăugat cele două tabele și indexul pentru căutarea planurilor după membru. A fost verificată pe un PostgreSQL 17.11 separat, cu liste, creare, validarea izolării între două conturi, reordonare și ștergere. Apoi migrarea a fost aplicată în baza locală configurată pentru aplicație. Operațiile demonstrative au folosit exclusiv baza izolată.

Au trecut și cele 359 de teste Flask cu PostgreSQL simulat, cele 15 teste React cu API simulat și build-ul TypeScript/Vite. Verificarea vizuală în browser rămâne de făcut.

## Pregătire pentru Render și Neon

`render.yaml` definește un singur Web Service în Frankfurt, pe planul Free, cu auto-deploy dezactivat. Gunicorn rulează Flask, care servește React la `/interfata/` și API-ul la `/api/v1/` pe același origin. Configurația `FITNESS_PRODUCTION=1` folosește secretele din mediu, HTTPS prin proxy-ul Render, cookie securizat, CSRF, debug dezactivat și TLS Neon cu verificarea certificatului și a hostname-ului. Datele aplicației folosesc fusul `Europe/Bucharest`.

Scriptul manual `database/init_neon.py` aplică schema de bază, indexurile și schema planurilor într-o tranzacție, pe o bază Neon goală. Contul ADMIN se creează prin CLI cu parolă ascunsă. Administratorul creează profilurile și conturile ANTRENOR și MEMBRU din React. Pașii și verificările înainte de push sunt în [ghidul Render și Neon](DEPLOY_RENDER_NEON.md).

Verificat pe macOS 11.7.11, Python 3.13.2, Node.js 22.23.4 și npm 10.9.9. Au trecut 359 de teste Flask cu PostgreSQL simulat, 15 teste React cu API simulat, build-ul TypeScript/Vite și validarea configurației Gunicorn. Clientul Flask a verificat servirea React și a fișierelor JS/CSS, cookie-urile securizate, HSTS, 401 și CSRF prin simularea proxy-ului HTTPS. O instanță PostgreSQL 17.11 temporară a confirmat cele 14 tabele, cele 9 indexuri FK, indexul planurilor, lipsa conturilor și refuzul reinițializării.

Baza PostgreSQL a proiectului nu a fost accesată, iar publicarea, conexiunea reală la Neon și testarea în browser rămân de făcut. Pentru utilizarea publică susținută rămâne limitarea încercărilor de autentificare și a înscrierilor publice. Fișierele noi și cele existente care încă apar ca neurmărite trebuie revizuite și adăugate înainte de push.

## Date demonstrative pentru Neon

Utilizatorul a confirmat că schema din `neondb` este instalată și tabelele sunt goale. Scriptul manual `python -m database.seed_neon` adaugă trei membri, doi antrenori, patru clase viitoare, un tip de abonament, trei abonamente și trei plăți. Creează câte un cont activ ADMIN, ANTRENOR și MEMBRU, cu parole citite interactiv și hash-uite cu scrypt. Rerularea păstrează datele și parolele existente. Scriptul refuză o bază cu alte date de aplicație și nu face parte din build-ul sau pornirea Render.

Verificat pe PostgreSQL temporar și izolat: inserare, rerulare fără duplicate, refuzul unei baze cu date și rollback după o eroare indusă. Autentificarea prin API și accesul în funcție de rol au trecut pentru toate cele trei conturi, folosind configurația Flask de producție cu proxy HTTPS simulat. Au trecut și 359 de teste Flask cu PostgreSQL simulat și 15 teste React cu API simulat. Neon și baza PostgreSQL a proiectului nu au fost accesate pentru această etapă. Comanda de populare este în [ghidul Render și Neon](DEPLOY_RENDER_NEON.md#populare-completă-a-unei-baze-neon-goale).
