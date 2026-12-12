# Conturi personale și verificarea e-mailului

## Cum își face un coleg cont

Deschide `/interfata/`, alege **Creează cont de membru** și completează numele, prenumele, e-mailul, username-ul și parola de două ori. Deschide cel mai recent mesaj Fitness Manager, introdu parola aleasă și apasă **Confirmă adresa**. Acest pas evită activarea de către un scanner de linkuri și cere ca persoana care confirmă să cunoască parola contului. Apoi te poți conecta cu username-ul sau e-mailul și parola.

**Retrimite e-mailul de verificare** emite un link nou. **Am uitat parola** trimite un link către adresa verificată a unui cont activ. După resetare, sesiunile anterioare expiră și te autentifici din nou. Dacă ai deja la sală un profil fără cont, administratorul îți poate asocia un cont acelui profil.

## Ce serviciu să aleg

| | Google Apps Script și MailApp | Resend prin API |
|---|---|---|
| Pentru cine | O grupă universitară, cu un cont Google și fără domeniu de e-mail propriu | Un proiect cu domeniu propriu și acces la DNS |
| Expeditor | Adresa contului Google care autorizează scriptul | Adresă de pe domeniul verificat |
| Limite publicate | 100 de destinatari pe zi pentru un cont personal, de regulă 1.500 pentru Workspace. Politicile instituției pot limita publicarea. | Planul Free indică 100 de e-mailuri pe zi și 3.000 pe lună. |
| Operare | Administrezi scriptul, semnătura și cota Google. Un apel neautorizat nu poate trimite mesaje, dar poate consuma execuții ale scriptului. | Cheie API cu drept de trimitere, verificare DNS și evenimente de livrare în consola furnizorului. |

**Pentru prezentarea universitară pe Render Free recomand MailApp dacă nu ai un domeniu propriu.** Cu un domeniu pe care îl administrezi, Resend simplifică diagnosticarea livrărilor. Ambele integrări folosesc HTTPS pe portul 443. Render Free blochează porturile SMTP 25, 465 și 587. [Cote Google](https://developers.google.com/apps-script/guides/services/quotas) · [Planuri Resend](https://resend.com/pricing) · [Domenii Resend](https://resend.com/docs/dashboard/domains/introduction) · [Limite Render Free](https://render.com/docs/free)

## Opțiunea A · Google Apps Script

1. Creează un proiect independent în [Google Apps Script](https://script.google.com/). În editor, copiază conținutul [Code.gs](../integrations/google-apps-script/Code.gs) și salvează.
2. Generează local un secret distinct de `SECRET_KEY`, de exemplu cu `openssl rand -hex 32`. În **Project Settings → Script properties**, adaugă `MAIL_SIGNING_SECRET` cu valoarea generată și `PUBLIC_ORIGIN` cu valoarea exactă `https://fitnessmanagerbd2.onrender.com` (fără slash final).
3. În **Deploy → New deployment → Web app**, selectează **Execute as me**, iar la acces alege **Anyone**, astfel încât Flask să poată apela Google fără login în browser. Autorizează permisiunea MailApp pentru contul expeditor. Copiază URL-ul de deployment care se termină în `/exec`. Dacă administratorul Workspace interzice accesul extern, folosește un cont permis sau opțiunea B. [Publicarea aplicațiilor web Google](https://developers.google.com/apps-script/guides/web) · [MailApp](https://developers.google.com/apps-script/reference/mail/mail-app)
4. La publicarea aprobată, în **Render → serviciul Fitness Manager → Environment**, setează `MAIL_PROVIDER=apps_script`, `PUBLIC_ORIGIN=https://fitnessmanagerbd2.onrender.com`, `APPS_SCRIPT_URL` cu URL-ul de la pasul 3 și `MAIL_SIGNING_SECRET` cu **același secret**. Păstrează `SECRET_KEY` și conexiunea Neon existente. Variabilele sunt folosite exclusiv de Flask.
5. După modificarea codului Google, actualizează deploymentul prin **Manage deployments → Edit → New version**. Dacă rotești secretul, actualizează ambele medii.

Flask semnează corpul mesajului cu HMAC-SHA-256. Scriptul verifică semnătura, fereastra de 180 de secunde și un identificator unic, rezervat sub blocare pentru a refuza reluarea cererii. Destinatarul este unic, iar subiectul și linkul sunt construite din șabloane fixe. Frontend-ul nu primește URL-ul expeditorului sau secretul. Răspunsul JSON Google poate folosi un redirect către domeniul de conținut Google. [Content Service](https://developers.google.com/apps-script/guides/content)

## Opțiunea B · Resend

1. În **Resend → Domains**, adaugă un domeniu sau subdomeniu pe care îl deții. Creează la furnizorul DNS înregistrările cerute de Resend și așteaptă starea **Verified**. Adresa Render a site-ului poate rămâne aceeași. Pentru mesajele de autentificare lasă dezactivată urmărirea clickurilor și a deschiderilor. [Verificarea domeniului](https://resend.com/docs/dashboard/domains/introduction)
2. În **API Keys**, creează o cheie **Sending access** restrânsă la acel domeniu. Păstrează cheia în mediul serverului. [Cheile Resend](https://resend.com/docs/dashboard/api-keys/introduction)
3. În **Render → Environment**, setează `MAIL_PROVIDER=resend`, `PUBLIC_ORIGIN=https://fitnessmanagerbd2.onrender.com`, `RESEND_API_KEY` și `MAIL_FROM`. Pentru ultima valoare folosește adresa simplă de expediere de pe domeniul verificat. Flask apelează direct `https://api.resend.com/emails`. [Trimitere prin Resend](https://resend.com/docs/send-with-python)

## Model PostgreSQL și conturile existente

[Migrarea 06](../database/06_verificare_email.sql) extinde `utilizatori` și creează `limite_autentificare`. După migrare sunt 14 tabele de domeniu și un tabel tehnic. Materialele academice ale etapelor 1 și 4 descriu versiunea anterioară.

| Situație | Comportament |
|---|---|
| MEMBRU nou, înscris public | Inactiv, cu `asteapta_email=true`. Activarea prin ADMIN este blocată și în backend. Confirmarea corectă deblochează numai înscrierea respectivă. |
| Cont existent activ, inclusiv ADMIN și ANTRENOR | Își păstrează parola, rolul și accesul. Pentru a înrola adresa în recuperarea parolei, folosește **Retrimite e-mailul de verificare**, apoi confirmă cu parola actuală. |
| Cont vechi inactiv sau suspendat | Nu se activează prin solicitarea unui link. Pentru conturile standard administrate, administratorul decide în continuare activarea. |
| Adresă de exemplu sau parolă pierdută înainte de prima verificare | Pentru recuperare este nevoie de intervenția administratorului, după identificarea titularului. Adresa înscrisă anterior nu este declarată automat verificată. |
| Adresă schimbată | Se revocă verificarea, tokenul și sesiunile existente. Titularul trebuie să confirme noua adresă. |

Username-ul și e-mailul contului au indexuri unice fără diferențiere de majuscule. Un username public nou nu poate conține `@`. În cazul identificatorilor istorici care seamănă cu o adresă, loginul acordă prioritate username-ului. Conturile noi publice sunt MEMBRU indiferent de parametrii formularului. Crearea de ANTRENOR rămâne disponibilă administratorului.

Parolele noi sunt hash-uite cu scrypt. Tokenul are 32 de octeți aleatori. PostgreSQL păstrează doar SHA-256, scopul și expirarea. Confirmarea este valabilă **60 de minute**, resetarea **15 minute**. Linkul are tokenul în fragmentul URL. React îl elimină din bara de adrese și îl trimite numai în corpul cererii POST cu CSRF. Consumul și schimbarea contului se execută în aceeași tranzacție, cu blocarea rândului. O retrimitere invalidează linkul anterior. [Recomandări OWASP pentru resetarea parolei](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Contoarele din PostgreSQL sunt comune workerilor Gunicorn. În 10 minute, aplicația permite 60 de cereri de login per adresă de conexiune, 15 per identificator, 30 de solicitări de mesaje per adresă de conexiune și 25 de încercări de consum al linkurilor. Limita pe adresa de e-mail este de 5 solicitări pe oră. Cheile sunt HMAC, iar rândurile expirate sunt curățate la cererile următoare. În spatele unui proxy, mai mulți colegi pot împărți limita aceleiași adrese de conexiune. Cererile pentru e-mailuri existente, necunoscute sau neeligibile primesc același mesaj și HTTP 202. O configurație de expediere absentă produce HTTP 503 pentru toate adresele.

În serviciul web, trimiterea începe după commit, separat de răspunsul public. Coada este limitată și se află în memoria workerului. Dacă serviciul repornește înaintea expedierii, furnizorul eșuează sau coada este ocupată, titularul poate solicita un mesaj nou. HTTP 202 confirmă primirea cererii. Livrarea efectivă se verifică în căsuța destinatarului. Aplicația nu jurnalizează tokenul, parola sau corpul mesajului.

## Publicare după confirmare

1. Verifică diferențele Git și include numai fișierele intenționate. Păstrează secretele exclusiv în mediul serverului. Configurează un **singur** expeditor. Păstrează auto-deploy dezactivat și pregătește o copie de siguranță sau un punct de restaurare Neon.
2. Pe o ramură de test Neon, apoi pe baza de producție autorizată, verifică mai întâi eventualele coliziuni istorice. Interogarea următoare returnează numere, fără adrese sau username-uri.

   ```sql
   SELECT
     (SELECT count(*) FROM (SELECT lower(email) FROM public.utilizatori
                            GROUP BY lower(email) HAVING count(*) > 1) e) AS coliziuni_email,
     (SELECT count(*) FROM (SELECT lower(username) FROM public.utilizatori
                            GROUP BY lower(username) HAVING count(*) > 1) u) AS coliziuni_username;
   ```

3. Dacă ambele valori sunt zero, execută **întregul** `database/06_verificare_email.sql` o singură dată în SQL Editor pe baza aleasă. Scriptul este tranzacțional. Dacă există coliziuni, oprește publicarea și clarifică identitatea conturilor înainte de a le corecta. Nu rula scripturile de inițializare sau de populare pe baza existentă. Dacă Flask folosește un rol SQL separat de proprietar, acordă-i SELECT, INSERT, UPDATE și DELETE pe `public.limite_autentificare` și verifică drepturile existente pe `utilizatori`, `membri` și `roluri`.
4. Publică versiunea revizuită a aplicației **după** migrare. În Render salvează variabilele și pornește deploymentul manual al commitului revizuit. Build-ul existent compilează React și Gunicorn servește API-ul pe același domeniu. Verifică mai întâi dacă un cont existent se poate conecta.
5. Cu acordul titularului, fă prima trimitere reală către o adresă controlată. Verifică înscrierea, confirmarea și autentificarea, apoi resetarea și refuzul parolei vechi. Verifică folderul Spam și cota furnizorului dacă mesajul întârzie. Pentru conturile existente, verifică adresa cât timp titularul cunoaște parola.
6. Dacă publicarea trebuie oprită, păstrează datele conturilor și oprește accesul public cât timp revii la versiunea precedentă. Codul anterior oferea înscriere de antrenori și nu verifica versiunea sesiunii. Reactivarea acelui cod public necesită revizuirea celor două comportamente. Nu inversa migrarea prin ștergere de tabele sau coloane.

## Reproducerea verificărilor locale

Din rădăcina proiectului, cu mediul Python și dependențele frontend instalate:

```bash
site/.venv/bin/python -m pytest site/tests -q
site/.venv/bin/python -m pytest site/integration/test_email_accounts.py -q
npm test --prefix frontend
npm run build --prefix frontend
```

Suita de integrare necesită Node.js, `pg_config` și utilitarele serverului PostgreSQL. Creează un cluster privat temporar cu date fictive, exclusiv pe socket Unix. Transportul HTTPS este interceptat. Contractul Google rulează în Node cu MailApp și celelalte servicii simulate. Testele pot fi repetate fără cont Google, domeniu, cheie Resend sau credențiale Neon.


Rezultatele rulării locale din 11 decembrie 2026 au fost **358 Flask**, **18 React**, **6 teste cu PostgreSQL 17.11** și un build TypeScript/Vite reușit. Firefox a parcurs înscrierea, confirmarea, conectarea prin e-mail, resetarea și reconectarea prin username cu parola nouă. Testele au inclus și expirarea, consumul concurent al unui link, rotația la retrimitere, limitele de cereri, revocarea sesiunilor, recuperarea după o eroare simulată de expediere și compatibilitatea dintre Flask și scriptul Google.

### Verificare Google fără expediere

După publicarea versiunii curente din Code.gs, rulează din rădăcina proiectului `site/.venv/bin/python integrations/google-apps-script/verifica.py`. Introdu URL-ul /exec și secretul la promptul ascuns. Diagnosticul semnat verifică originea proiectului și disponibilitatea cotei MailApp. Cererea nu conține destinatar și nu apelează sendEmail. Pentru repetiția Neon, folosește [controlul read-only](../database/06_control_ramura_test.sql) înainte și după migrare pe aceeași ramură de test.
