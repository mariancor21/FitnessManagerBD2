# Inventarul, vechimea și înghețarea directă

**Inventar.** Un rând reprezintă un lot omogen de piese cu aceeași categorie, greutate unitară, stare și locație. ADMIN adaugă, modifică și șterge loturi din **Inventar**. Pentru o intervenție înregistrează data și descrierea. O intervenție păstrează o referință obligatorie către lot, astfel încât acesta nu mai poate fi șters accidental. ANTRENOR poate consulta stocul și istoricul. Statisticile însumează bucățile pe stare. Dacă se defectează o singură piesă dintr-un lot, administratorul ajustează cantitatea și înregistrează piesa separat.

**Profil.** MEMBRU deschide **Profilul meu**. ADMIN deschide **Membri → Istoric** pentru persoana respectivă. Vechimea calendaristică pornește din data înscrierii din profil și este calculată cu AGE. Contractul curent are starea ACTIV și cuprinde ziua curentă. Prima dată de după contract este data expirării. Istoricul include și perioadele anterioare. Indicatorul financiar însumează zilele contractuale ale abonamentelor cu cel puțin o plată EFECTUATA, inclusiv duratele viitoare contractate. O plată parțială califică acel contract; schema nu alocă plățile pe zile. Mai multe plăți pe același contract nu îi multiplică durata. Zilele adăugate pentru freeze sunt scăzute din durată.

**Freeze direct.** În profil, data implicită este astăzi și durata este o zi. La confirmare, membrul vede noua expirare și istoricul. Un freeze de o zi astăzi înseamnă acces reluat mâine. Membrul poate alege până la cinci zile consecutive, inclusiv din ultima zi a abonamentului. Intervalele folosesc sfârșit exclusiv. Perioadele alăturate ale aceluiași contract se pot însuma până la cinci zile; nu există plafon lunar. Activitățile deja rezervate în interval trebuie rezolvate separat. O prelungire care ar suprapune alt contract activ este refuzată. Istoricul păstrează titularul care a activat freeze-ul, perioada și momentul activării. ADMIN îl consultă din istoricul membrului. Suspendarea administrativă existentă rămâne o operațiune separată.

**Integritate.** API-ul blochează rândul membrului, apoi contractul, în aceeași ordine cu celelalte operații de abonament. Verifică intervalele contigue cu range_agg. PostgreSQL respinge suprapunerile prin EXCLUDE. Inserarea și modificarea expirării se confirmă împreună. Rezervarea și programarea folosesc același blocaj al membrului și verifică intervalul complet al activității.

## Publicare după confirmare

1. Creează o ramură Neon de test pornind de la versiunea cu migrarea 06 deja aplicată. Selectează ramura explicit. Verifică prezența tabelului limite_autentificare și absența celor trei tabele din 07.
2. Rulează integral [migrarea 07](../database/07_inventar_inghetari.sql) pe acea ramură. Așteaptă 18 tabele de bază în public, 18 chei externe și vederea istoric_contracte. Verifică drepturile rolului Flask pe tabele, vedere și secvențele identity dacă diferă de proprietarul schemei.
3. Cu aplicația conectată la ramura de test, repetă o înghețare azi de o zi, retrimite-o și verifică faptul că expirarea se schimbă o singură dată. Verifică inventarul pe roluri și autentificarea prin e-mail, păstrând expedierea simulată la test.
4. După aprobare, pregătește un punct de restaurare, aplică numai 07 în producție, apoi publică versiunea revizuită a aplicației prin deployment manual. Configurația Google existentă este suficientă. Dacă trebuie retras codul, oprește temporar rezervările: versiunea veche nu cunoaște înghețările deja activate.

Verificare locală din directorul proiectului:

```bash
site/.venv/bin/python -m pytest site/tests -q
site/.venv/bin/python -m pytest site/integration -q
npm test --prefix frontend
npm run build --prefix frontend
```

## Rezultate locale

Pe 12 decembrie 2026 au trecut 358 de teste Flask cu baza simulată, 20 de teste React și 10 teste de integrare pe clustere PostgreSQL temporare. Build-ul de producție a trecut. Au fost executate verificatorul SQL 04 pe schema 07, două cereri concurente pentru aceeași zi, respingerea unei a șasea zile consecutive, testul ultimei zile contractuale, conflictele cu activități și contracte și autentificarea prin e-mail după migrare. Verificarea interfețelor noi a folosit jsdom. Expeditorul a fost simulat.

## Fișierele extensiei

| Zonă | Create | Actualizate |
|---|---|---|
| PostgreSQL | `database/07_inventar_inghetari.sql` | `database/04_verificari.sql`, `database/init_neon.py`, `database/seed_neon.py` |
| Flask | `site/fitness_manager/extensions_api.py` | `site/fitness_manager/__init__.py`, `site/fitness_manager/activities.py` |
| React | `frontend/src/features/Gym.tsx` | `frontend/src/App.tsx`, `frontend/src/features/Modules.tsx` |
| Teste | `site/integration/test_gym.py`, `frontend/src/features/Gym.test.tsx` | — |
| Materiale academice | `docs/EXTENSII_07.md` | `docs/ETAPA_1_MODELARE.md`, `docs/model_relational.svg`, `docs/postgres - fitness_manager - public.png`, `docs/Fitness_Manager_BDII.docx`, `docs/Fitness_Manager_BDII.pptx`, `docs/SCENARIU_PREZENTARE.md` |
| Pornire și publicare | — | `README.md`, `docs/demonstratie_temporara.py`, `docs/DEPLOY_RENDER_NEON.md`, `docs/CONTEXT_PROIECT.md` |
