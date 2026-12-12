# Etapa 4 BDII — Efectul indexurilor asupra interogărilor Fitness Manager

**Data experimentului:** 10 decembrie 2026. **Sistem:** PostgreSQL 17.11, macOS 11.7.11, Intel x86-64. **Unitatea de observație:** o execuție a unei interogări SQL pe un set fix de date fictive.

## Obiectiv și interogări

Studiul urmărește două operații din aplicația Flask. Ipoteza este că un index reduce munca atunci când primele sale coloane sau predicatul său corespund filtrului interogării.

| Interogare | Operația din aplicație | Parametru fixat în experiment |
|---|---|---|
| Q1. Istoricul abonamentelor | `member_history` selectează abonamentele unui membru, face `JOIN` cu tipul, sortează descrescător după data de început și returnează maximum 100. | Membrul fictiv 4242. [SQL executat](../database/benchmark/istoric.sql) |
| Q2. Încasări lunare | `dashboard` însumează doar plățile cu statusul `EFECTUATA` din luna curentă. Am înlocuit limitele calculate din ceasul serverului cu începutul și sfârșitul unei luni fixe, pentru ca rezultatul să poată fi reprodus inclusiv anul viitor. | Intervalul de la 1 iunie 2025 inclusiv la 1 iulie 2025 exclusiv. [SQL executat](../database/benchmark/incasari.sql) |

Ambele interogări provin din [API-ul Flask](../site/fitness_manager/api.py). Timpul măsurat aparține executorului PostgreSQL. Randarea React, conexiunea, transferul prin rețea și timpul de planificare sunt în afara acestei măsurători.

## Date și metodologie

1. Programul creează un cluster nou cu `initdb`, într-un director temporar privat. Instanța acceptă conexiuni exclusiv pe socketul Unix din acel director. Programul verifică directorul serverului înainte de a aplica [schema de bază](../database/01_schema.sql) și [migrarea planurilor](../database/05_planuri_antrenament.sql).
2. Generatorul determinist creează **12.000 de membri, 4 tipuri, 288.000 de abonamente și 288.000 de plăți**. Fiecare membru are câte un abonament pentru fiecare dintre cele 24 de luni din 2024–2025. Datele de start sunt distribuite în primele 27 de zile ale lunii. Există o plată per abonament, iar 80% dintre plăți sunt efectuate. Volumul modelează istoricul unei săli mari sau al unei rețele, cu suficiente pagini pentru a distinge căutarea selectivă de scanarea completă. [Generatorul SQL](../database/benchmark/date_fictive.sql)
3. Se execută o singură dată `VACUUM (ANALYZE)` pe cele patru tabele populate. Statisticile permit estimarea selectivității, iar harta de vizibilitate permite accesul exclusiv prin index acolo unde indexul conține toate informațiile necesare. Ulterior, rândurile și statisticile tabelelor sunt păstrate pe durata celor trei faze.
4. **A — Bază.** Se păstrează indexurile impuse de PK și `UNIQUE`, precum și indexul din migrarea planurilor, care privește alt tabel. **B — Proiect.** Se aplică [cele nouă indexuri FK](../database/02_indexuri.sql). Pentru Q1 este relevant `idx_abonamente_id_membru`. Indexul pe `plati.id_abonament` servește alte interogări decât filtrarea încasărilor pe lună. **C — Experimental.** Se adaugă [un singur index candidat](../database/benchmark/index_experimental.sql) pe `plati(data_plata) INCLUDE (suma) WHERE status_plata = 'EFECTUATA'`.
5. Pentru fiecare pereche interogare–fază se execută mai întâi SELECT-ul și se compară rezultatul integral cu cel din faza A. Urmează o execuție de încălzire și **cinci execuții măsurate** prin `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`. Comparația folosește mediana câmpului `Execution Time`. Bufferele provin de la nodul rădăcină al aceleiași execuții mediane. Adunarea nodurilor părinte și copil ar dubla numărătoarea.
6. Configurația folosește 128 MiB de buffere partajate, pagini de 8 KiB, fără lucrători paraleli la interogări, fără JIT și fără autovacuum în clusterul de laborator. Optimizatorul alege singur metoda de scanare. [Toate setările înregistrate și cele 30 de planuri brute](dovezi/etapa4_planuri.json)

## Reproducerea experimentului

Sunt necesare Python 3 și o instalare completă PostgreSQL pentru macOS sau Linux, cu `pg_config` în PATH și `initdb`, `pg_ctl`, `postgres`, `psql` în directorul indicat de `pg_config --bindir`. Pentru comparație cu rezultatele publicate se poate folosi versiunea 17.11. Rulează ca utilizator obișnuit, din rădăcina repository-ului. Prima comandă de mai jos verifică dovezile livrate. Următoarele generează și verifică o serie proprie, într-un fișier temporar separat.

```bash
python3 database/benchmark/rezumat.py docs/dovezi/etapa4_planuri.json
rezultat=$(mktemp /tmp/fitness-etapa4-XXXXXX)
python3 database/benchmark/ruleaza.py > "$rezultat" &&
  python3 database/benchmark/rezumat.py "$rezultat"
```

[Programul de reproducere](../database/benchmark/ruleaza.py) folosește exclusiv biblioteca standard Python. El pornește și oprește propria instanță. [Programul de verificare](../database/benchmark/rezumat.py) recalculează medianele, verifică numărul de măsurători și compară amprentele rezultatelor SQL între faze. Niciuna dintre comenzi nu necesită conturi Fitness Manager, un URL Neon sau fișierul de configurare al aplicației.

## Rezultate măsurate

Seria arhivată a început măsurătorile la 19:53 UTC. Q1 a returnat aceleași **24 de abonamente**, în aceeași ordine, în toate fazele. Q2 a returnat de fiecare dată **1.200.000,00 RON** din **9.600 de plăți efectuate**. Intervalul din coloana a patra cuprinde minimul și maximul celor cinci execuții.

| Interogare | Fază | Mediană (ms) | Min–max (ms) | Shared hit | Shared read | Acces la tabelul principal |
|---|---|---:|---:|---:|---:|---|
| Q1. Istoric | A | 53,228 | 46,304–65,851 | 2.122 | 0 | Seq Scan pe abonamente |
| Q1. Istoric | B | 0,425 | 0,406–0,867 | 30 | 0 | Bitmap Index Scan și Bitmap Heap Scan |
| Q1. Istoric | C | 0,611 | 0,407–0,977 | 30 | 0 | Același acces ca în B |
| Q2. Încasări | A | 56,502 | 45,025–66,542 | 2.441 | 0 | Seq Scan pe plăți |
| Q2. Încasări | B | 49,952 | 49,735–70,737 | 2.441 | 0 | Seq Scan pe plăți |
| Q2. Încasări | C | 3,842 | 3,212–5,917 | 41 | 0 | Index Only Scan pe indexul experimental |

**Q1 — utilitatea unui index existent.** În faza A, PostgreSQL parcurge 288.000 de abonamente și elimină 287.976 prin filtru. În faza B, indexul B-tree `idx_abonamente_id_membru` găsește pozițiile celor 24 de abonamente. Executorul citește apoi paginile necesare din tabel pentru coloanele cerute de `a.*`. Sortează cele 24 de rezultate și păstrează scanarea secvențială pentru catalogul de numai patru tipuri. Timpul median este de aproximativ **125 de ori mai mic**, iar accesările de buffere scad de la 2.122 la 30. Indexul măsurat ocupă 2.203.648 de octeți.

**Q2 — alegerea coloanei și a predicatului.** În fazele A și B, PostgreSQL citește același număr de buffere și elimină aceleași 278.400 de plăți. Diferența dintre medianele acestor faze nu poate fi atribuită unui index folosit de raport. În C, indexul parțial conține doar plățile efectuate, cheia ordonată permite acces direct la intervalul lunii, iar `INCLUDE (suma)` furnizează valoarea necesară agregării. Planul a citit 9.600 de intrări și a raportat `Heap Fetches: 0`. Față de configurația proiectului (B), mediana a scăzut de la 49,952 la 3,842 ms, o accelerare de **aproximativ 13 ori**. Accesările de buffere au scăzut de la 2.441 la 41. Indexul candidat ocupă 7.290.880 de octeți.

**Interpretarea bufferelor.** Un `shared hit` înseamnă că pagina cerută se afla deja în memoria partajată PostgreSQL. Contorul poate include accesări repetate ale aceleiași pagini. În toate cele șase planuri mediane, `shared read` a fost zero. Câștigul observat în acest experiment cu memoria încălzită constă în examinarea unui număr mai mic de pagini și rânduri. Pentru costul citirilor fizice ar fi necesar un experiment separat cu memoria rece.

## Concluzii și limite

Indexul FK livrat de proiect este eficient pentru consultarea istoricului individual. Pentru încasările lunare, criteriile decisive sunt intervalul calendaristic și statusul plății. Indexul candidat merită evaluat dacă raportul este frecvent și tabelul crește. Introducerea sa într-o bază operațională ar consuma spațiu și ar adăuga lucru la inserări și la confirmarea plăților. Experimentul a măsurat citirile.

Setul sintetic are distribuții regulate și plăți inserate în ordine lunară. O bază cu plăți modificate frecvent poate necesita accesări ale tabelului chiar și la un `Index Only Scan`, deoarece harta de vizibilitate se schimbă. Cele cinci repetări descriu variația locală. Latența Neon, utilizatorii concurenți și alte distribuții ale datelor necesită măsurători proprii.

**Etapa academică 4 este completă.** Dovezile includ generatorul determinist, cele două SELECT-uri, fazele de indexare, planurile brute, verificarea egalității rezultatelor și interpretarea diferențelor. Verificarea de regresie a aplicației a trecut separat cu 359 de teste Flask (PostgreSQL simulat) și 15 teste React (API simulat). Măsurătorile de mai sus provin din execuții pe PostgreSQL real, în clusterul temporar.
