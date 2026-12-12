# Etapa 1 BDII — Proiectarea bazei de date Fitness Manager

Modelul urmărește două activități ale sălii: vânzarea și plata abonamentelor, respectiv planificarea claselor și antrenamentelor personale. Contul oferă acces la aplicație, iar profilul identifică persoana în operațiunile sălii. Astfel, administratorul poate înregistra un membru și înainte ca acesta să primească un cont.

## Diagrama entitate–relație

![Modelul relațional cu 18 tabele, chei și multiplicități. Relațiile sunt descrise și în tabelul următor.](model_relational.svg)

[Diagramă vectorială pentru proiecție și zoom](model_relational.svg) · [PNG de 3400 × 1920 pentru slide-uri](postgres%20-%20fitness_manager%20-%20public.png)

Modelul fizic rezultă din [cele 12 tabele inițiale](../database/01_schema.sql) și migrările pentru [planuri](../database/05_planuri_antrenament.sql), [e-mail](../database/06_verificare_email.sql) și [inventar și înghețări](../database/07_inventar_inghetari.sql). Diagrama prezintă coloanele de legătură și cheile. În dicționar, PK desemnează cheia primară, FK cheia externă și UQ o constrângere de unicitate. După migrările 06 și 07 există 16 chei întregi identity și o cheie binară pentru limitarea cererilor. [Reguli pentru inventar și abonamente](EXTENSII_07.md). Tabelul de asociere a specializărilor are PK compusă.

## Dicționarul celor 18 tabele

| Tabel | Ce reprezintă un rând | Chei și atribute descriptive |
|---|---|---|
| `membri` | Un profil de membru | PK `id_membru`, UQ `email`. Nume, prenume, telefon, data nașterii și data înscrierii. |
| `antrenori` | Un profil de antrenor | PK `id_antrenor`, UQ `email`. Nume, prenume, telefon, data angajării și salariu opțional. |
| `roluri` | Un rol disponibil | PK `id_rol`, UQ `denumire`, descriere opțională. Backend-ul recunoaște ADMIN, ANTRENOR și MEMBRU. |
| `utilizatori` | Un cont de autentificare | PK `id_utilizator`. `username` și `email` sunt unice separat. FK obligatorie `id_rol`. FK opționale, unice separat: `id_membru`, `id_antrenor`. Mai conține hash-ul parolei, starea activă și data creării. |
| `specializari` | O specializare din catalog | PK `id_specializare`, UQ `denumire`, descriere opțională. |
| `antrenori_specializari` | Asocierea dintre un antrenor și o specializare | PK `(id_antrenor, id_specializare)`. Fiecare componentă este și FK către catalogul sau profilul corespunzător. |
| `tipuri_abonamente` | O ofertă din catalog | PK `id_tip`, UQ `denumire`. Durată în zile, preț și descriere opțională. |
| `abonamente` | O perioadă contractată de un membru | PK `id_abonament`, FK `id_membru`, `id_tip`. Data de început, data de sfârșit și status. |
| `plati` | O operațiune de plată pentru un abonament | PK `id_plata`, FK `id_abonament`. Sumă, data și ora, metodă și status. |
| `clase_fitness` | O clasă programată la o anumită oră | PK `id_clasa`, FK `id_antrenor`. Denumire, moment de început, durată, capacitate și descriere. |
| `rezervari_clase` | Rezervarea unui membru la o clasă | PK `id_rezervare`, FK `id_membru`, `id_clasa`. UQ `(id_membru, id_clasa)`, data rezervării și status. |
| `programari_personale` | O ședință între un membru și un antrenor | PK `id_programare`, FK `id_membru`, `id_antrenor`. Moment de început, durată, status și observații. Aceeași pereche poate avea ședințe diferite. |
| `planuri_antrenament` | Un plan personal al unui membru | PK `id_plan`, FK `id_membru`. Nume și descriere, cu șir vid implicit pentru descriere. |
| `exercitii_plan` | O poziție dintr-un plan | PK `id_exercitiu`, FK `id_plan`, UQ `(id_plan, ordine)`. Nume liber, serii, repetări, greutate și pauză opționale. |
| `limite_autentificare` | Contor de cereri | PK cheie HMAC, număr cereri și expirare. |
| `echipamente` | Lot în inventar | PK id_echipament, categorie, denumire, kg, cantitate, stare și locație. |
| `mentenanta` | Intervenție asupra unui lot | PK id_interventie, FK id_echipament, data și descrierea intervenției. |
| `inghetari` | Perioadă de freeze activată de membru | PK id_cerere, FK id_abonament și id_utilizator, început, sfârșit exclusiv și momentul activării. |

## Cardinalități și integritate referențială

În fiecare rând de mai jos, FK se află în tabelul copil. În afara celor două asocieri opționale cont–profil, fiecare copil trebuie să aibă exact un părinte pentru fiecare FK. Un părinte poate exista înaintea primului copil.

| Părinte | Copil și coloana FK | Copii pentru un părinte |
|---|---|---|
| roluri | utilizatori.id_rol | 0..N |
| membri | utilizatori.id_membru | 0..1 |
| antrenori | utilizatori.id_antrenor | 0..1 |
| membri | abonamente.id_membru | 0..N |
| tipuri_abonamente | abonamente.id_tip | 0..N |
| abonamente | plati.id_abonament | 0..N |
| antrenori | antrenori_specializari.id_antrenor | 0..N |
| specializari | antrenori_specializari.id_specializare | 0..N |
| antrenori | clase_fitness.id_antrenor | 0..N |
| membri | rezervari_clase.id_membru | 0..N |
| clase_fitness | rezervari_clase.id_clasa | 0..N, cu capacitatea verificată de aplicație la rezervare |
| membri | programari_personale.id_membru | 0..N |
| antrenori | programari_personale.id_antrenor | 0..N |
| membri | planuri_antrenament.id_membru | 0..N |
| planuri_antrenament | exercitii_plan.id_plan | 0..40 |
| echipamente | mentenanta.id_echipament | 0..N |
| abonamente | inghetari.id_abonament | 0..N |
| utilizatori | inghetari.id_utilizator | 0..N |

**1:1 opțional.** O valoare nenulă din fiecare FK de profil poate apărea într-un singur cont. SQL permite ambele coloane nule și interzice completarea lor simultană. Flask verifică și corespondența rolului: ADMIN fără profil, MEMBRU cu profil de membru și ANTRENOR cu profil de antrenor. [Verificarea profilului](../site/fitness_manager/auth.py)

**M:N.** Un antrenor poate avea mai multe specializări, fiecare fiind accesibilă mai multor antrenori. PK compusă elimină asocierea repetată. Membrii și clasele sunt legați prin rezervări, cu o singură rezervare pentru fiecare pereche. Ședințele personale materializează relația membru–antrenor și pot repeta perechea la alte ore. Abonamentul leagă membrul de tipul ales și păstrează intervalul fiecărei contractări.

**Ștergere.** Singura FK cu `ON DELETE CASCADE` este `exercitii_plan.id_plan`. La ștergerea unui plan dispar pozițiile sale. Celelalte 17 FK folosesc acțiunea implicită `NO ACTION`. De exemplu, o plată existentă protejează abonamentul referit împotriva ștergerii.

## Constrângeri de domeniu și reguli ale aplicației

- **Abonamente și plăți.** Catalogul cere durată strict pozitivă și preț cel puțin zero. Abonamentul cere sfârșit ulterior începutului și acceptă ACTIV, EXPIRAT, SUSPENDAT sau ANULAT. Plata cere sumă pozitivă, metodă CASH, CARD sau TRANSFER și stare EFECTUATA, IN_ASTEPTARE sau RESPINSA. DDL folosește tipuri zecimale exacte pentru bani. Aplicația tratează sfârșitul perioadei ca exclusiv și verifică suprapunerile sub blocare pe membru. [Abonamente](../site/fitness_manager/subscriptions.py)
- **Activități.** Capacitatea clasei și duratele claselor și ședințelor sunt strict pozitive. Rezervările admit CONFIRMATA, ANULATA și FINALIZATA, iar ședințele PROGRAMATA, FINALIZATA și ANULATA. FK și UQ asigură existența profilurilor și unicitatea rezervării. Capacitatea disponibilă și suprapunerile dintre intervale depind de mai multe rânduri și sunt verificate tranzacțional în backend. [Clase și programări](../site/fitness_manager/activities.py)
- **Planuri.** Numele planului și exercițiului trebuie să conțină text după eliminarea spațiilor marginale. Poziția este între 1 și 40 și este unică în plan. SQL permite plan gol și poziții neconsecutive. Seriile sunt între 1 și 100, repetările între 1 și 1.000, greutatea între 0 și 9.999,99 kg, pauza între 0 și 3.600 s. Operațiile membrului filtrează planul după proprietar. [Planurile personale](../site/fitness_manager/workouts.py)
- **Profiluri.** Numele și emailurile profilurilor sunt obligatorii. Salariul antrenorului poate lipsi, iar o valoare prezentă trebuie să fie cel puțin zero. Unicitatea emailului se aplică separat în fiecare tabel. Un cont poate avea o adresă diferită de cea de contact a profilului. [Editarea contului](../site/fitness_manager/accounts.py)

## Normalizarea până la 3NF

**Prima formă normală (1NF).** O coloană descrie o singură valoare din domeniul ei. Un plan cu trei exerciții are un rând în `planuri_antrenament` și trei rânduri în `exercitii_plan`. Astfel se poate schimba pauza unui exercițiu fără rescrierea unei liste. În mod analog, fiecare specializare atribuită unui antrenor ocupă un rând în tabela de legătură.

**A doua formă normală (2NF).** Fiecare atribut neprim depinde de întreaga cheie candidată. În `antrenori_specializari` perechea de FK constituie cheia și nu există atribute descriptive dependente de o singură componentă. În `rezervari_clase`, atât identificatorul, cât și perechea obligatorie `(id_membru, id_clasa)` identifică o rezervare. Data și statusul caracterizează perechea. Analog, `(id_plan, ordine)` identifică prescripția exercițiului: poziția 1 poate avea serii diferite în două planuri. FK opționale și unice din conturi exprimă legături opționale; prezența valorilor NULL le împiedică să fie chei candidate pentru toate conturile.

**A treia formă normală (3NF).** Pentru fiecare dependență funcțională netrivială, determinantul trebuie să fie o supercheie sau atributul determinat să aparțină unei chei candidate. Pentru dependențele de domeniu modelate aici, separarea tabelelor evită în special următoarele dependențe tranzitive și anomalii de actualizare:

| Dependență din domeniu | Cum este reprezentată |
|---|---|
| `id_utilizator → id_rol` și `id_rol → denumire, descriere` | Contul stochează FK. Descrierea rolului se actualizează o singură dată în `roluri`. |
| `id_abonament → id_tip` și `id_tip → denumire, durata_zile, pret` | Oferta curentă se păstrează în catalog. Datele de început și sfârșit descriu intervalul contractat. Durata catalogului se poate modifica ulterior. |
| `id_plata → id_abonament` și `id_abonament → id_membru` | Membrul unei plăți se obține prin JOIN. Suma efectivă este un fapt al operațiunii și rămâne independentă de prețul curent al ofertei. |
| `id_rezervare → id_clasa` și `id_clasa → id_antrenor, capacitate` | Capacitatea și antrenorul apar la clasă. O modificare a capacității nu cere actualizarea rezervărilor. |
| `id_exercitiu → id_plan` și `id_plan → id_membru` | Proprietarul este memorat la plan. Același nume liber de exercițiu poate avea prescripții diferite în poziții diferite. |

Concluzia de 3NF se referă la aceste chei și reguli de domeniu. Coincidențele din datele de test nu stabilesc dependențe funcționale. În particular, emailul contului și emailul de contact sunt editabile separat. Dacă s-ar introduce o regulă nouă de identitate permanentă între cele două, proiectarea lor ar trebui reevaluată.

## Exemple SQL

**1. Încasări realizate pe tip de abonament.** Cele două JOIN-uri identifică oferta asociată fiecărei plăți. Suma provine din istoricul plăților efectuate.

```sql
SELECT t.denumire, count(*) AS plati, sum(p.suma) AS incasari
FROM public.plati p
JOIN public.abonamente a USING (id_abonament)
JOIN public.tipuri_abonamente t USING (id_tip)
WHERE p.status_plata = 'EFECTUATA'
GROUP BY t.id_tip, t.denumire
ORDER BY t.denumire;
```

**2. Antrenori cu cel puțin două clase.** GROUP BY formează un grup pentru fiecare antrenor. HAVING selectează grupurile după numărare.

```sql
SELECT id_antrenor, count(*) AS clase
FROM public.clase_fitness
GROUP BY id_antrenor
HAVING count(*) >= 2
ORDER BY id_antrenor;
```

**3. Membri care încă nu au un plan.** Subinterogarea corelată caută planuri numai pentru membrul curent.

```sql
SELECT m.id_membru
FROM public.membri m
WHERE NOT EXISTS (
    SELECT 1 FROM public.planuri_antrenament p
    WHERE p.id_membru = m.id_membru
)
ORDER BY m.id_membru;
```

**4. Numărul exercițiilor din fiecare plan.** LEFT JOIN păstrează și planurile goale. COUNT aplicat cheii exercițiului întoarce zero pentru acestea.

```sql
SELECT p.id_plan, p.id_membru, count(e.id_exercitiu) AS exercitii
FROM public.planuri_antrenament p
LEFT JOIN public.exercitii_plan e USING (id_plan)
GROUP BY p.id_plan, p.id_membru
ORDER BY p.id_plan;
```

## Validare pe PostgreSQL

Verificarea din 10 decembrie 2026 a folosit un cluster PostgreSQL 17.11 nou, accesibil pe un socket Unix privat. În ordine, au fost aplicate scripturile 01, 02 și 05. [Setul fictiv 03](../database/03_date_test.sql) a fost încărcat de două ori pentru verificarea rerulării. Pentru exemplele despre planuri, membrul fictiv 1 a primit două planuri: primul cu două exerciții pe pozițiile 1 și 2, al doilea gol.

| Verificare executată | Rezultat observat |
|---|---|
| Catalogul PostgreSQL și diagrama | Versiunea istorică 05: 14 tabele, 14 PK, 15 FK, 11 constrângeri UNIQUE și 21 CHECK. Cele 15 muchii din diagrama versiunii 05 corespundeau perechilor copil–părinte și coloanelor FK din catalog. Cele două FK de profil sunt nullable. Există o singură ștergere în cascadă. |
| [Verificatorul SQL](../database/04_verificari.sql), secțiunile 1–8 | Execuție în tranzacție READ ONLY. Toate cele 14 tabele au fost găsite și numărate, cele 35 de indexuri sunt valide și pregătite. Toate cele 12 numărători pentru datele introduse de scriptul 03 au corespuns valorilor așteptate. JOIN-ul demonstrativ a întors 4 rânduri. |
| Verificatorul, secțiunile 9–12 | Zero rânduri în fiecare rezultat: clase demo peste capacitate, conturi demo activate, legături lipsă în planuri, respectiv poziții duplicate sau în afara intervalului. |
| Exemplele 1 și 2 | Tipul lunar: 2 plăți și 360,00 RON. Tipul trimestrial: 2 plăți și 900,00 RON. Cei doi antrenori au avut câte 2 clase. |
| Exemplele 3 și 4 | Membrii 2, 3 și 4 nu aveau plan. Pentru cele două planuri ale membrului 1, numărătoarea a întors 2 și 0 exerciții. |
| Compatibilitatea cu aplicația | Ulterior verificării datelor, clientul de test Flask a folosit conturi fictive și sesiuni de test pe același cluster. Toate cele 21 de cereri GET la API au răspuns 200: 10 pentru ADMIN, 7 pentru MEMBRU, 4 pentru ANTRENOR. Au fost citite, între altele, istoricul unui membru, raportul, clasele, calendarul și lista de planuri. Acest control verifică execuția interogărilor cu PostgreSQL real. |
| Regresie Flask | 359 de teste trecute, separat, cu conexiunile PostgreSQL simulate de suita proiectului. |

Pentru repetarea inspecției pe o copie de test deja pregătită se execută `psql -X -v ON_ERROR_STOP=1 -f database/04_verificari.sql` cu conexiunea explicit selectată către acea copie. Valorile de referință din secțiunea 7 corespund exclusiv setului 03, care populează cele 12 tabele inițiale. Secțiunile 6, 11 și 12 acoperă și cele două tabele de planuri.
