# FitnessManager · interfață React conectată la Flask

React 18, TypeScript, Vite 6, Tailwind CSS 3, componente shadcn/ui locale cu Radix, Lucide React, Motion 12 și Recharts 3. Interfața folosește datele PostgreSQL prin API-ul Flask `/api/v1`, cu sesiunea existentă și CSRF. Datele demonstrative nu sunt folosite în aplicație.

## Pornire prin dublu clic

Din Finder deschide `Porneste Fitness Manager.command` din rădăcina proiectului. Scriptul compilează frontend-ul, pornește Flask pe un port liber și deschide `/interfata/`. Lasă Terminalul deschis. Oprire: Ctrl+C. PostgreSQL trebuie să fie pornit pentru autentificare și date.

După schimbări, oprește și repornește scriptul pentru a recompila frontend-ul. Dacă lipsesc dependențele, rulează din rădăcină:

```bash
npm ci --prefix frontend
```

## Conectare

Introdu username-ul și parola contului activ. Rolul ADMIN/ANTRENOR/MEMBRU provine din backend. Membrii și antrenorii noi pot trimite o cerere de pe pagina de autentificare. În **Conturi**, ADMIN filtrează după **Inactive**, caută username-ul sau emailul și apasă **Activează** în dreptul contului. Lista are și filtru după rol, cu 20 de conturi pe pagină. Pentru un profil deja existent, ADMIN creează contul pe acel profil din **Conturi**.

## Dezvoltare

Din rădăcina proiectului, într-un terminal:

```bash
cd site
.venv/bin/python -m flask --app app run --host 127.0.0.1 --port 5000
```

În alt terminal, din rădăcină:

```bash
npm run dev --prefix frontend
```

Deschide http://127.0.0.1:5173/interfata/. Vite redirecționează `/api` către Flask pe portul 5000. Pentru alt port Flask, ajustează proxy-ul din `vite.config.ts`. În pornirea prin Finder nu este necesar proxy: Flask servește frontend-ul și API-ul de pe aceeași origine.

## Module și permisiuni

- ADMIN: dashboard, membri cu căutare/filtru după abonament și paginare, istoric membru, profiluri antrenori, catalog și asociere specializări, abonamente și statusuri, evidență plăți, clase, participanți, calendar, programări, conturi și rapoarte/exporturi CSV.
- MEMBRU: dashboard personal, catalog și activare abonamente proprii, propriile plăți, clase viitoare, rezervări/anulări, calendar și programări personale.
- ANTRENOR: propriile clase, participanții lor, calendar și programări, vizualizarea specializărilor proprii. Fără date financiare sau administrarea conturilor.
- Notificări în aplicație pentru expirări în 1–7 zile și programări personale în următoarele 7 zile, filtrate pe rol. Nu sunt emailuri, notificări push sau notificări persistente cu citit/necitit.

Login-ul se restaurează din cookie-ul Flask HttpOnly. În localStorage se păstrează doar tema. Modificările trimit `X-CSRFToken`, iar validările și controlul proprietarului rămân în Flask/SQL. API-ul nu expune hash-uri sau parole.

Plățile sunt înregistrări manuale, fără procesare bancară. Suma salvată este independentă de prețul curent din catalog; prețul contractual al abonamentului nu este memorat separat. Activarea abonamentului nu generează o plată. Suspendarea nu prelungește perioada, iar anularea nu șterge istoricul. Rapoartele numără numai plăți `EFECTUATA`; evoluția membrilor reprezintă înscrierile și totalul profilurilor existente la data raportării, fără reconstrucția profilurilor șterse anterior.

## Verificare și compatibilitate

```bash
npm run build --prefix frontend
npm test --prefix frontend
site/.venv/bin/python -m pytest site/tests -q
```

Verificat pe macOS Big Sur 11.7.11 Intel, Node.js 22.23.4, npm 10.9.9. Păstrăm Vite 6 și Tailwind 3; build-ul țintește Safari 14. Graficele se încarcă separat. Motion și graficele respectă preferința pentru mișcare redusă; există și tabele cu valorile graficelor.

Testele React folosesc jsdom și răspunsuri API simulate. Testele Flask folosesc PostgreSQL simulat, inclusiv pentru operațiile de scriere. Interogările GET principale au fost verificate separat pe PostgreSQL local în tranzacții strict doar de citire, cu roluri injectate în contextul de verificare: nu reprezintă validarea login-ului sau a operațiilor de scriere pe baza reală. Verificarea vizuală în browser și concurența pe PostgreSQL izolat rămân de făcut. Nu sunt necesare migrări pentru aceste module.
