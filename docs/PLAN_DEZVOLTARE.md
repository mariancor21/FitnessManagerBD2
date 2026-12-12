# FitnessManagerBD2: analiză și etape

## Etapa academică 1 BDII — finalizată la 10 decembrie 2026

[Documentația modelului](ETAPA_1_MODELARE.md) explică relațiile și normalizarea, iar [diagrama ER](model_relational.svg) prezintă cele 14 tabele. [Verificatorul SQL](../database/04_verificari.sql) și cele patru exemple au fost executate pe PostgreSQL 17.11 izolat.

## Etapa academică 4 BDII — finalizată la 10 decembrie 2026

[Raportul de performanță](ETAPA_4_PERFORMANTA.md) documentează cele două interogări ale aplicației, cele trei configurații și comparația pe date identice. [Scripturile](../database/benchmark/) reproduc experimentul, iar [dovezile JSON](dovezi/etapa4_planuri.json) conțin cele 30 de planuri măsurate. Numerotarea etapelor de dezvoltare de mai jos aparține planului intern.

## Starea verificată la 4 noiembrie 2026

Aplicație Flask modulară, PostgreSQL 17.11 local. Verificarea bazei a folosit o tranzacție doar de citire: 12 tabele publice și coloanele abonamentelor corespund schemei analizate. Nu reprezintă un audit complet al calității datelor.

| Prioritate | Implementat | De completat |
| --- | --- | --- |
| Dashboard-uri | Template-uri ADMIN, ANTRENOR, MEMBRU, indicatori și navigare distincte | Alerte de expirare în etapa 1; indicatori suplimentari ulterior |
| Design | Bootstrap, stiluri locale, culori pe rol, grile responsive, meniu mobil pliabil și controale tactile | Verificare vizuală pe dispozitive și finisare unitară |
| Calendar | Calendar lunar interactiv, grilă compactă pe telefon, selectarea zilei, rezervări și creare programări; liste și agenda antrenorului | Verificare vizuală, filtre suplimentare și vizualizare săptămânală |
| Rezervări | Capacitate, duplicate, anulare, suprapuneri membru/antrenor, blocări tranzacționale | Teste de concurență pe PostgreSQL izolat |
| Abonamente/plăți | Catalog, activare fără suprapuneri, istoric personal, listarea plăților | Înregistrarea plăților, flux de corectare, preț istoric independent de catalog |
| Rapoarte | Agregări administrative și CSV cu protecție pentru formule | PDF, filtre pe perioadă, controlul dimensiunii exporturilor |
| Notificări | Mesaje flash pentru operații | Alerte de expirare în etapa 1; notificări persistente ulterior |

## Permisiuni existente

- ADMIN: administrarea membrilor, conturilor, antrenorilor, catalogului și claselor; rapoarte și toate programările/plățile.
- ANTRENOR: propriile clase, participanții acestora, propriile programări și agenda proprie; poate crea ședințe pentru membri numai cu el însuși ca antrenor. Fără abonamente, plăți sau rapoarte.
- MEMBRU: clase viitoare, rezervări și programări proprii, propriile abonamente și plăți.

Identitatea și rolul se reîncarcă din baza de date la fiecare cerere. Conturile inactive și profilurile incompatibile sunt respinse. Decoratorii controlează rolul în backend; filtrele SQL controlează proprietarul. Modificările necesită CSRF. Testele existente verifică matricea GET/POST, tentative de schimbare a proprietarului și accesul la înregistrări străine.

## Etape

1. Consolidare fără migrare: păstrarea dashboard-urilor distincte, alerte vizuale pentru abonamente active care expiră în 1–7 zile, teste de izolare și revalidare a accesului. ADMIN vede primele 10 expirări globale, MEMBRU numai propriile expirări, ANTRENOR nu interoghează abonamentele. Datele sunt evaluate față de CURRENT_DATE în PostgreSQL; data de sfârșit rămâne exclusivă. Nu se schimbă automat statusurile stocate.
2. Calendar lunar implementat la `/calendar`, cu interval limitat la grila lunii și filtrare în backend pe rol. Refolosește regulile de rezervare și formularul de programări. Antrenorii pot programa ședințe proprii pentru membri. Fără migrare. Rămân filtre suplimentare, vizualizare săptămânală și teste de concurență într-o bază separată.
3. Flux administrativ de înregistrare a plăților, validări și istoric; filtre pentru rapoarte și export PDF/CSV. Migrare separată pentru preț istoric/audit dacă este necesară.
4. Finisarea interfeței, stări goale/încărcare/eroare, navigare pe mobil, contrast și tastatură. Verificări vizuale în browser.

## Protejarea datelor și validare

Etapa 1 nu modifică schema, nu rulează scripturile de populare și nu scrie în baza existentă. Modificările viitoare ale schemei vor fi scripturi SQL separate, versionate, fără DROP TABLE sau ștergeri de date. Funcțiile de ștergere existente în aplicație nu sunt apelate în această etapă.

Testele Flask folosesc conexiuni simulate și interzic conexiunile PostgreSQL reale. Ele validează controlul accesului, compunerea interogărilor și comportamentul interfeței, dar nu demonstrează execuția SQL sau concurența reală; acestea necesită teste de integrare separate.

## Modernizare React — prima etapă realizată

Frontend separat în `frontend/`, fără schimbarea aplicației Flask sau a bazei: login demonstrativ, navigare și dashboard pe rol, date fictive marcate explicit, dark mode, listă filtrabilă de membri și pagini demonstrative de program/abonamente. Build TypeScript/Vite reușit, 4 teste jsdom și 271 teste Flask trecute. Fără Playwright pe macOS Big Sur și fără validare vizuală.

Următoarea etapă necesită definirea contractelor JSON și integrarea sesiunii Flask/CSRF, apoi înlocuirea datelor fictive. Se păstrează filtrele SQL pe proprietar, rolurile reale și regulile tranzacționale. Nu sunt introduse schimbări de schemă prin modernizarea frontend-ului.

## Actualizare: module conectate — 4 noiembrie 2026

Integrarea API/sesiune/CSRF este implementată, iar interfața React utilizează datele reale prin Flask. Modulele conectate: dashboard cu grafice și încasări, membri cu filtre/istoric/formulare, antrenori și specializări, abonamente cu activare/status, plăți manuale, clase/rezervări/calendar/programări, conturi, rapoarte și CSV, alerte în aplicație. Nu au fost necesare migrări. Pornirea prin Finder deschide interfața reală.

Priorități rămase: validare vizuală pe mobil/desktop și accesibilitate, verificarea login-ului cu conturi reale și a scrierilor pe o bază de test separată, teste reale de concurență. Ulterior: filtre de perioadă suplimentare, PDF și, numai după analiză/aprobare de schemă dacă este necesar, audit financiar/preț contractual istoric/notificări persistente. A se vedea starea verificată și limitele în CONTEXT_PROIECT.md.
