# Instrucțiuni pentru FitnessManagerBD2

La începutul unei conversații despre acest proiect, citește `docs/CONTEXT_PROIECT.md` și, când este relevant, `docs/PLAN_DEZVOLTARE.md`. Verifică fișierele curente înainte de a presupune că rezumatul este încă actual.

- Comunică în română și explică modificările pe înțelesul utilizatorului, inclusiv dacă necesită schimbări în baza de date.
- Dezvoltă aplicația Flask existentă din `site/`; păstrează funcționalitățile care funcționează.
- Păstrează datele PostgreSQL existente. Modificările schemei se fac prin scripturi de migrare separate, fără DROP TABLE sau ștergerea datelor. Nu rula scripturile de populare peste baza existentă.
- QR-ul, cardul de membru și istoricul de acces au fost eliminate explicit din scopul proiectului; nu le reintroduce fără o cerere nouă.
- Aplică permisiunile ADMIN/ANTRENOR/MEMBRU în backend și filtrează proprietarul în SQL. Păstrează verificările CSRF, capacitate, suprapuneri și blocările tranzacționale.
- Pentru verificare folosește `site/.venv/bin/python -m pytest site/tests -q`. Testele unitare simulează baza de date; nu le prezenta drept teste de integrare PostgreSQL sau verificări vizuale.
- Nu afișa și nu salva în documentație conținutul `site/.env`, parole sau date personale.
- După modificări semnificative, actualizează `docs/CONTEXT_PROIECT.md` cu starea verificată și lucrările rămase.
