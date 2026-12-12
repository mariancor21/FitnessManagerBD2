# Fitness Manager – susținere în 8 minute și 30 de secunde

**Cornea Marian · 22C33-A · Baze de Date II**

Deschide dinainte repository-ul, DBeaver, pagina Render, prezentarea PowerPoint și o fereastră privată pentru aplicația demonstrativă. Folosește site-ul public pentru a arăta publicarea. Execută autentificările și scrierile pe copia temporară cu date fictive, unde traseul de mai jos a fost verificat.

## Pregătirea copiei pentru demonstrație

Pe macOS sau Linux sunt necesare PostgreSQL cu `pg_config` și utilitarele serverului, Python, Node.js și npm. Testarea din 10 decembrie 2026 a folosit PostgreSQL 17.11, Python 3.13 și Node.js 22. Din rădăcina pachetului de predare, rulează:

```bash
python3 -m venv site/.venv
site/.venv/bin/python -m pip install -r site/requirements.txt
npm ci --include=dev --prefix frontend
npm run build --prefix frontend
site/.venv/bin/python docs/demonstratie_temporara.py
```

Alege la prompt parolele temporare pentru cele trei conturi. Programul folosește un socket PostgreSQL privat, deschide un port HTTP liber pe 127.0.0.1 și afișează adresa de vizitat. Ține terminalul deschis. La Ctrl+C, serverul se oprește și directorul temporar este eliminat. La următoarea pornire clasele vor fi din nou în viitor. Pentru DBeaver folosește conexiunea existentă în mod de citire sau diagrama inclusă în documentul Word.

**Ce primește profesorul.** La verificare, clona curată a commitului public `0db3222` a instalat dependențele și a compilat și servit aplicația. Launcherul Finder și materialele academice noi lipsesc din acel commit. Pentru demonstrația reproductibilă folosește pachetul local complet, cu directorul `docs/`. Comanda verificată pentru serverul Flask într-o clonă cu baza și variabilele de mediu deja configurate este, din `site/`, `.venv/bin/python -m flask --app app run --host 127.0.0.1`. Build-ul React se servește la `/interfata/`.

Pentru a prezenta extensia 07 pe copia temporară, intră la **Profilul meu** și activează o zi începând azi. Compară expirarea înainte și după. În **Inventar**, ADMIN poate crea un lot și înregistra o intervenție. Diagrama actuală are 18 tabele și 18 FK.

## Desfășurare

| Timp | Ce arăt | Ce spun sau verific pe ecran |
|---|---|---|
| 0:00–0:40 | [Repository GitHub](https://github.com/mariancor21/FitnessManagerBD2) | „În database sunt schema și migrările, în site sunt API-ul și testele, iar în frontend se află interfața React.” Deschide scripturile 01 și 05. |
| 0:40–1:35 | DBeaver și diagrama ER | În conexiunea de citire deschide schema public și diagrama schemei. Urmărește membri → abonamente → plăți și membri → planuri → exerciții. Arată perechea unică (membru, clasă) și cele două FK opționale de profil. Dacă diagrama DBeaver nu e deschisă, arată [ERD-ul vectorial](model_relational.svg). |
| 1:35–2:10 | [Site-ul pe Render](https://fitnessmanagerbd2.onrender.com/interfata/) | Arată formularul real de login. Explică traseul browser → Flask pe Render → PostgreSQL pe Neon. Schimbă vizibil fila la copia locală pentru operațiile cu date. |
| 2:10–3:35 | MEMBRU · CRUD complet | Intră cu `demo_neon_membru`. În **Planurile mele**, creează „Circuit demonstrativ”, adaugă „Genuflexiuni”, 3 serii × 10 repetări și salvează. Deschide planul, modifică la 12, salvează și redeschide. Șterge-l cu confirmare și arată lista actualizată. |
| 3:35–4:35 | MEMBRU · rezervare și ședință | În **Clase fitness** rezervă **Demo Yoga**. Arată rezervarea CONFIRMATA și 9/10 locuri libere. În **Programări personale** creează o ședință cu antrenorul acelei clase în aceeași zi la **16:00**, 45 min. Clasa începe la 18:00. Selectează explicit data în formular. |
| 4:35–5:30 | ANTRENOR · verificarea rezultatului | Ieși și intră cu `demo_neon_antrenor`. La **Clase fitness → Participanți**, deschide Demo Yoga. Arată membrul înscris, apoi ședința de 45 min în **Programări personale**. Rolul vede numai activitățile atribuite lui. |
| 5:30–6:35 | ADMIN · raport și CSV | Intră cu `demo_neon_admin`. În **Rapoarte**, arată încasările de 540 RON. Descarcă **Export plăți CSV** și **Export statistici CSV**. Primul are trei plăți, al doilea are 12 luni. Într-un editor CSV selectează UTF-8 și separatorul punct și virgulă. |
| 6:35–7:55 | Planurile PostgreSQL | În [raportul etapei 4](ETAPA_4_PERFORMANTA.md) compară Q1 A→B și Q2 B→C. Q1: 53,228 → 0,425 ms, 2.122 → 30 accesări de buffere. Q2: 49,952 → 3,842 ms, 2.441 → 41. Arată [planurile brute](dovezi/etapa4_planuri.json). Indexul pentru încasări a fost folosit exclusiv în laborator. |
| 7:55–8:30 | Concluzie | „Cheia unică împiedică rezervarea dublă, tranzacția protejează ultimul loc, iar indexul util depinde de filtrul interogării.” Menționează validarea pe trei roluri și limitele de mai jos. |

## Ce a fost verificat și unde

| Context | Dovezi și limite |
|---|---|
| GitHub și Render | Ramura publică main și pagina HTTPS au răspuns în ziua repetiției. Pagina publică a returnat HTTP 200. Disponibilitatea instantanee din ziua susținerii trebuie verificată din nou. |
| PostgreSQL local existent | Citire cu READ ONLY impus și verificat: 14 tabele, conturi active cu profil compatibil pentru toate cele trei roluri, 7 plăți și **zero clase viitoare cu loc liber**. Rezervarea nu poate fi demonstrată pe aceste date în starea observată. Catalogul a fost inspectat prin SQL; navigarea DBeaver nu a fost automatizată. |
| Neon și conturile online | Loginul cu parolele de producție, datele curente din Neon și scrierile pe site-ul public nu au fost verificate. Disponibilitatea formularului public nu confirmă existența unei clase rezervabile. |
| Copia temporară | Datele sunt generate de funcția de populare demonstrativă din repository, pe o bază nouă. Trei loginuri reale, CRUD, rezervare, participant, ședință vizibilă antrenorului, raport și ambele exporturi au trecut prin Flask cu PostgreSQL real. Scrierile au fost verificate prin API. Capturile MEMBRU, ANTRENOR și ADMIN provin din Firefox, după operații. Launcherul livrat a fost verificat separat prin autentificare HTTP pe fiecare rol. |
| Performanță | Comparațiile folosesc seria arhivată a etapei 4. Cele 540 RON aparțin demonstrației de interfață, iar 1.200.000 RON aparțin setului sintetic al benchmarkului. |

## Două probleme React de cunoscut la demonstrație

1. **Răspuns API invalid.** În `frontend/src/lib/api.ts`, o eroare de decodare după HTTP 200 poate lăsa promisiunea rezolvată. Un formular care navighează după succes poate ieși fără confirmarea validă a salvării. Pentru demonstrație, redeschide înregistrarea. Corecția propusă este respingerea răspunsului cu `ApiError` înainte de navigare.
2. **Ziua selectată în calendar.** Butonul „Programare nouă” din `frontend/src/features/Modules.tsx` deschide ruta fără parametrul `zi`. Formularul nu preia automat ziua selectată. Alege manual data și ora. Corecția propusă este transmiterea parametrului până la cererea GET a formularului.

Aceste două observații provin din auditul aplicației. Etapa de documentare nu a modificat codul React.
