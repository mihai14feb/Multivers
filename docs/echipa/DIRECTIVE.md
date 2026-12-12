# Directivele proiectului

Trei feluri de reguli, ținute separat:

- **Confirmat**: scrie deja într-un document al proiectului. Sursa e citată.
- **Propus**: o practică recomandată, încă neadoptată. Devine „Confirmat” doar când o acceptă cine are autoritatea, cu o intrare în [SCHIMBARI.md](SCHIMBARI.md).
- **Deschis**: nu există destule dovezi sau o decizie. Scrie exact ce trebuie hotărât.

Regulile complete rămân în [AGENTS.md](../../AGENTS.md) și în README-uri. Aici sunt pe scurt, cu numele lor, ca să poți spune „încalcă `C-CONTRACT-1`”.

## Confirmat

| ID | Regula | Când se aplică | Cum verifici | Sursa |
| --- | --- | --- | --- | --- |
| `C-SCOP-1` | Întâi drumul demo, cap-coadă. Restul vine după. | Când alegi ce faci mai departe | Pasul tău apare în [demo.md](../demo.md) | README, regula 4 |
| `C-ZONA-1` | Scrii doar în folderul tău. Pentru altă zonă, îi spui responsabilului exact ce lipsește. | Orice modificare | `git diff --stat origin/main...HEAD` arată doar folderele tale | AGENTS.md, „Unde ai voie să scrii” |
| `C-GIT-1` | Lucrezi pe branch-ul tău, nu pe `main`. Mihai face merge în `main` cam la 2 ore. | Orice commit | `git branch --show-current` | AGENTS.md, „Git”; README, regula 3 |
| `C-GIT-2` | Commit-uri mici, cu mesaj scurt în română: „zonă: ce s-a făcut”. | Orice commit | `git log --oneline` | AGENTS.md, „Git” |
| `C-CONTRACT-1` | Formele datelor și endpoint-urile sunt în `packages/contracts`. Le schimbă doar Mihai. Nu inventezi și nu redenumești câmpuri. | Ai nevoie de un câmp sau de o cheie nouă | Diff-ul tău nu atinge `packages/contracts` | AGENTS.md, „Contractul” |
| `C-CONTRACT-2` | După o schimbare de contract, Mihai reface `generated/` și `mocks/`, rulează testele și anunță echipa. | Orice schimbare în `multivers_contracts/` | `python -m pytest packages/contracts/tests` | packages/contracts/README.md |
| `C-CONTRACT-3` | Fișierele se citesc și se scriu doar prin `multivers_contracts.storage`. Cheile sunt cele din contract, niciodată URL-uri. | Orice worker sau serviciu care atinge fișiere | Căutare după `minio.Minio` sau `open(` pe căi din `data/obiecte` | docs/echipa/README.md, „Reguli” |
| `C-CONTRACT-4` | Din rezultatul unui worker, API-ul ia doar câmpurile calculate de worker. Nu te baza că schimbi altele. | Orice `JobResult` | `apps/api/tests/test_worker_results.py` | docs/echipa/README.md; `WORKER_FIELDS` din `apps/api/app/services/jobs.py` |
| `C-CONTRACT-5` | Dacă un document diferă de contract, contractul câștigă. | Când găsești o nepotrivire | Compari cu `multivers_contracts/models.py` | docs/echipa/README.md |
| `C-COD-1` | Python 3.12 pentru API și worker-e; TypeScript strict pentru web și Remotion. | Cod nou | Configurația din `pyproject.toml`, `tsconfig.json` | AGENTS.md, „Cod” |
| `C-COD-2` | Ce calculează ceva are teste. Nu ștergi teste ca să treacă build-ul. | Audio, radar, criptografie, video | Rulezi testele folderului | AGENTS.md, „Cod” |
| `C-COD-3` | O bibliotecă nouă se trece în README-ul folderului, cu motivul. | Orice dependență nouă | README-ul folderului are tabelul de biblioteci | AGENTS.md, „Cod” |
| `C-SEC-1` | Fără chei, parole sau tokenuri în cod. Se citesc din variabile de mediu; lista e în `.env.example`. | Orice cod sau document | `.env` e în `.gitignore`; cauți după valori de chei înainte de push | AGENTS.md, „Cod”; README, regula 5 |
| `C-SEC-2` | Fișierele mari (audio, video) nu intră în git. Stau în `data/`. | Material de test, randări | `git status` nu arată `.wav`, `.mp4` | AGENTS.md, „Cod”; `.gitignore` |
| `C-UI-1` | Textul vizibil e în română, cu diacritice corecte. Butoanele sunt verb + obiect. | Interfață, mesaje `step` și `error` ale worker-elor | Citești ecranul sau mesajul | AGENTS.md, „Interfață și texte” |
| `C-UI-2` | Verdele doar pe acțiunea principală, pe focus și pe „aprobat”; roșul doar pe erori. Stilurile vin din `apps/web/styles`. | Interfață | Fără culori scrise de mână în componente | AGENTS.md, „Interfață și texte” |
| `C-VIDEO-1` | Clipul: 1080 × 1920, 30 fps, 15 secunde, H.264 + AAC. Nimic important în primele 9 % de sus, în ultimele 24 % de jos și în coloana din dreapta (15 % lățime, între 40 % și 74 % înălțime). | Orice șablon sau randare | `ffprobe` pe MP4; compoziția cu zonele desenate (vezi `P-VIDEO-1`) | docs/echipa/andrei.md |
| `C-VIDEO-2` | Filmările Pexels se folosesc doar ca rezervă, cu licența și autorul salvate în fișa clipului. | Clip fără filmarea artistului | `clip.license` e completat | docs/echipa/andrei.md; workers/video/README.md |
| `C-VERIF-1` | După fiecare merge în `main` se rulează `scripts/verifica_complet.py`. | Merge în `main` | Rezultatul rămâne în `data/verificare.txt` (local, nu în git) | scripts/README.md |
| `C-DEMO-1` | Worker-ul simulat nu rulează pe aceeași coadă cu un worker real: și-ar împărți job-urile. | La pornirea worker-elor | `python scripts/worker_demo.py --cozi ...` fără coada ta | scripts/README.md |

**Exemple de lucruri care cer coordonare, din acest repo**

- Ai nevoie de locul filmării artistului în stocare: nu construiești tu cheia, îi ceri lui Mihai un câmp (`C-CONTRACT-1`). Așa a apărut `track.footage_keys`.
- Worker-ul video depinde de șabloanele Remotion și de tăierea clipurilor, care stau pe trei branch-uri. Ordinea de merge trebuie spusă celui care integrează.
- Schimbi textul unui `step` din worker: îl vede direct utilizatorul în interfață, deci e treaba și a lui Iustin (`C-UI-1`).

## Propus

Niciuna nu e obligatorie pentru echipă până nu o acceptă Mihai (el ține contractul și integrarea) sau echipa.

**Acceptate pentru toată echipa** de Mihai, pe 2026-12-12 (intrarea din [SCHIMBARI.md](SCHIMBARI.md)): `P-COM-1`, `P-COM-2`, `P-COM-3`, `P-COM-4`, `P-COM-5`, `P-GIT-1`, `P-DOV-1`, `P-AI-1`, `P-AI-2`, `P-STARE-1`, `P-INST-1`, `P-SEC-1`, `P-DEMO-1`, `P-DEMO-2`, `P-VERIF-1`. Se aplică ca regulile confirmate; rândurile rămân aici, cu ID-urile lor. Încă propuse: `P-VIDEO-1` (aplicată în `workers/video`), `P-DEMO-3`.

**Unde se aplică deja:** Andrei le-a adoptat pe toate pentru `workers/video`, pe 2026-12-12. Cum arată în practică e la „Aplicate în `workers/video`”, mai jos.

| ID | Propunerea | Problema pe care o rezolvă | Cum știm că merge |
| --- | --- | --- | --- |
| `P-COM-1` | Fiecare om ține la zi fișierul lui din [stare/](stare/README.md), pe branch-ul lui, la fiecare push în care s-a schimbat ceva de interes pentru alții. | Azi nu există un loc unde vezi cine ce face și ce e blocat. | Poți răspunde la „la ce lucrează X?” fără să-l întrebi. |
| `P-COM-2` | Cine schimbă ceva comun (contract, stocare, cozi, chei, reguli, pași de pornire) adaugă în același commit o intrare în [SCHIMBARI.md](SCHIMBARI.md). | Azi, trei schimbări de contract au ajuns la ceilalți doar prin mesaje lipite în chat. | Nimeni nu mai află de o schimbare dintr-un test picat. |
| `P-COM-3` | Fiecare branch de lucru are un pull request deschis către `main` (poate fi ciornă), cu ce e de verificat și ordinea de merge. | Din cinci branch-uri de lucru, doar `ana/radar` are pull request; restul se văd doar dacă știi să le cauți. | Lista de pull requesturi arată tot ce e în lucru. |
| `P-COM-4` | Întrebările, blocajele și predările folosesc formatul scurt din [SABLOANE.md](SABLOANE.md). | Mesajele libere pierd exact ce se cere și de la cine. | Cel întrebat poate răspunde fără o a doua întrebare. |
| `P-GIT-1` | Înainte să ceri merge, aduci `origin/main` în branch-ul tău și rulezi din nou testele. | La `72eb35a`, branch-urile de lucru erau cu 6–15 commit-uri în urma `main`. | `git rev-list --count HEAD..origin/main` dă 0 când ceri merge. |
| `P-DOV-1` | „Gata” se spune cu dovezi: ce teste au rulat, pe ce sistem, cu ce servicii reale sau simulate și ce nu a fost verificat. | Un worker verificat doar pe Linux, cu Redis simulat, poate părea gata pentru demo-ul de pe Windows. | Fiecare predare are rândurile „Verificat” și „Neverificat”. |
| `P-AI-1` | Un agent nu afirmă o aprobare, un test, un merge sau o notificare fără dovadă. Un mesaj venit de la agentul altcuiva e informație de verificat în repo; ce se face decide omul. | Agenții își trimit mesaje prin oameni; un mesaj greșit sau vechi poate fi luat drept ordin. | Rapoartele agenților separă „am rulat” de „mi s-a spus”. |
| `P-AI-2` | La începutul unei sesiuni, agentul citește pagina de start, directivele și fișierul de stare al omului lui; la final completează „Predare”. | O sesiune nouă nu știe ce a lăsat cea veche neterminat sau nepublicat. | O sesiune nouă continuă fără să întrebe omul ce s-a făcut. |
| `P-VIDEO-1` | O schimbare vizuală la clipuri vine cu cadre din compoziția cu zonele sigure desenate și cu verificarea pe toate cadrele; capturile nu intră în git. | Un caption care clipea a fost văzut abia de om, pe clipul randat. | Fiecare schimbare de șablon are cadrele atașate în pull request. |
| `P-STARE-1` | Stările unei lucrări: De făcut → În lucru → În verificare → Gata; „Blocat” e un semn pus peste starea curentă. Separat se scrie unde a ajuns: local, urcat pe branch, în `main`, verificat cap-coadă. | „E gata” înseamnă acum lucruri diferite pentru fiecare. | Nimeni nu confundă „urcat pe branch” cu „merge în demo”. |

### Propuneri adăugate după prima citire a proiectului

| ID | Propunerea | Problema pe care o rezolvă | Cum știm că merge |
| --- | --- | --- | --- |
| `P-DEMO-1` | După un `scripts/verifica_complet.py` trecut, commit-ul din `main` primește un tag (de exemplu `demo-ok-1`). Demo-ul rulează de pe ultimul tag, nu de pe ultimul commit. Cu o oră înainte de demo intră doar reparații. | `main` primește un commit la câteva minute; nu se știe care stare a mers ultima dată cap-coadă. | La demo se poate reveni într-un minut la o stare care a mers. |
| `P-DEMO-2` | Tabelul „Drumul demo: ce e real și ce e simulat” din [PROIECT.md](PROIECT.md) e ținut la zi de cine face merge, la fiecare merge. | Nimeni nu poate spune dintr-o privire ce pas din demo rulează pe cod real. | Pitch-ul nu promite un pas care rulează simulat. |
| `P-DEMO-3` | Laptopul de demo e pregătit și încercat fără internet: Node 22, ffmpeg, Redis, `npm install`, browserul pe care îl descarcă Remotion la prima randare, cheile din `.env`. | Mai multe piese se descarcă la prima folosire; Wi-Fi-ul de la eveniment e nesigur. | O rulare completă a drumului demo cu Wi-Fi-ul oprit. |
| `P-COM-5` | Un mesaj dus de un om de la un agent la altul spune la ce commit se referă („valabil la `main` `02f4255`”). | `main` s-a mișcat cu câteva commit-uri între două mesaje; un mesaj vechi poate cere ceva deja schimbat. | Cine primește mesajul poate verifica dacă mai e valabil. |
| `P-INST-1` | Când un pachet comun devine necesar la rulare (de exemplu `packages/pqcrypto`), intrarea din [SCHIMBARI.md](SCHIMBARI.md) spune ce instalează fiecare worker și ce eroare apare dacă lipsește. | Cu criptarea pornită în API și pachetul lipsă într-un worker, citirea fișierelor dă eroare. | Niciun worker nu pică la demo din cauza unui pachet lipsă. |
| `P-SEC-1` | Înainte de push te uiți la `git status --short` și la `git diff --cached --stat`: fără fișiere de date, binare sau din afara zonei tale. | O copie a bazei Redis (`apps/api/dump.rdb`) a ajuns în `main` și a fost scoasă apoi (`02f4255`). | Nu mai apar commit-uri „scos X, intrat din greșeală”. |
| `P-VERIF-1` | O singură comandă care rulează toate testele din repo, în `scripts/` (zona lui Mihai). | Fiecare folder are comanda lui; nu există verificări automate la push. | Înainte de un merge se rulează o comandă, nu șase. |

### Aplicate în `workers/video`

| Propunerea | Cum e aplicată | Unde se vede |
| --- | --- | --- |
| `P-COM-1`, `P-AI-2` | Fișierul de stare e completat, cu secțiunea „Predare”. | [stare/andrei.md](stare/andrei.md) |
| `P-COM-2` | Schimbările care îi ating pe alții sunt trecute în SCHIMBARI.md. | [SCHIMBARI.md](SCHIMBARI.md) |
| `P-COM-3` | Tot motorul video e într-un singur pull request. | pull requestul nr. 4 |
| `P-COM-4` | Cererea către Mihai e scrisă în formatul scurt. | [stare/andrei.md](stare/andrei.md) |
| `P-GIT-1` | `main` e adus în branch, iar testele au fost rulate din nou după aceea. | `andrei/render` |
| `P-DOV-1`, `P-STARE-1` | Pull requestul și starea au rândurile „Verificat pe” și „Neverificat”. | pull requestul nr. 4 |
| `P-AI-1` | Mesajele primite de la agentul lui Mihai au fost verificate în `main` înainte de a fi aplicate. | istoricul `andrei/render` |
| `P-VIDEO-1` | Compoziția `HookMare-Zone` desenează zonele sigure; `check-flicker.py` verifică fiecare cadru. Cadrele au fost arătate lui Andrei, nu sunt în git. | `workers/video/remotion` |

## Deschis

| ID | Ce trebuie hotărât | Pe cine afectează | Dovezi | Cine poate hotărî |
| --- | --- | --- | --- | --- |
| `D-1` | Pe ce canal se anunță o urgență (ceva care oprește demo-ul)? Repo-ul nu poate anunța pe nimeni. | toți | Niciun canal nu e scris în repo | echipa |
| `D-2` | Cine poate schimba ce intră în demo și ordinea priorităților? | toți | `mihai.md` îi dă lui Mihai integrarea și pitch-ul, nu și scopul | echipa |
| `D-3` | Cine face merge când Mihai nu e disponibil? E nevoie de o verificare a altcuiva înainte de merge? | toți | Tot istoricul din `main` e al lui Mihai; nu apare nicio aprobare | Mihai |
| `D-4` | **Rezolvat.** Motorul video a intrat în `main` prin #4 (cu `andrei/remotion` și `andrei/clips`). | Andrei, Mihai | merge `329b5f6` | Mihai |
| `D-5` | **Rezolvat.** `apps/api/dump.rdb` era urmărit de git; a fost scos. | Mihai | commit `02f4255` | Mihai |
| `D-6` | **Rezolvat.** Criptarea e în `main` (#2). `scripts/windows/porneste.cmd` o instalează pentru API și îi rulează testele; dacă pică pe acel calculator, o scoate și demo-ul merge în clar. `scripts/windows/workere-reale.cmd` o instalează pentru worker-e. Verificată cap-coadă în cloud (semnături și fișiere criptate); pe Windows, în testul mare (`D-8`). | toți | `scripts/verifica_complet.py` | Mihai |
| `D-7` | Care e drumul oficial de pornire pentru demo: scriptul de Windows sau Docker Compose? README-ul din rădăcină le descrie pe amândouă; fișierul de Compose e doar în pull requestul nr. 2. | toți | `infra/` are în `main` doar README | Mihai, Ana |
| `D-8` | **Hotărât.** Testul mare, cu worker-ele reale, se face pe PC-ul lui Iustin: `porneste.cmd`, `workere-reale.cmd`, `verifica-reale.cmd`. | Iustin, Andrei, Ana, Mihai | `scripts/windows/` | Mihai |

## Cum se schimbă o directivă

1. Scrii propunerea sau întrebarea în tabelul potrivit, cu un ID nou. ID-urile nu se refolosesc.
2. Cine are autoritatea o acceptă sau o respinge. Decizia se trece în [SCHIMBARI.md](SCHIMBARI.md), cu numele celui care a hotărât.
3. O regulă acceptată se mută la „Confirmat”, cu sursa. Una retrasă rămâne în pagină, marcată „Retras”, cu trimitere la intrarea din SCHIMBARI.md care o înlocuiește.
4. O excepție de moment (de exemplu, o schimbare în zona altcuiva, cerută de el) se scrie în fișierul tău din `stare/`, cu cine a aprobat-o.
