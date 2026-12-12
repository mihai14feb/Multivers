# Stare · Iustin

Actualizat: 2026-12-12T20:35Z · de agentul Claude al lui Iustin, cu ce a rulat în această sesiune.

## Acum

| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| Prima versiune a interfeței (toate ecranele) | Gata | în `main` (#5) | `iustin/web` | — |
| Cererile rezolvate de API: aprobarea curentă, ISRC după încărcare | Gata | în `main` (#8) | `iustin/web` | — |
| Pregătirea pentru worker-ele reale: fișierul nou după randare, clipul eșuat cu motiv și reluare | Gata | în `main` (#12) | `iustin/web` | — |
| Interfața cu API-ul real, pe Windows | Gata | verificată pe PC-ul lui Iustin | — | — |
| Testul mare (`D-8`), cu toate worker-ele reale; separarea fără model | Gata | „Totul merge.”, 3 min 48 s | — | — |
| Separarea pistelor cu model, pe procesor | Gata | verificată pe PC-ul lui Iustin, cu fișierele de pe stick | — | — |
| Separarea pistelor cu model, pe placa video | De făcut | vreo 3 GB de descărcat; nu mai e nevoie pentru demo, care se face pe laptopul lui Mihai | — | doar pe o conexiune rapidă |
| Pagina de aprobare pe un telefon adevărat | Gata | verificată de Iustin: codul QR, sunetul, răspunsul semnat, apărut singur pe desktop | — | — |
| Tabelele pe laptopuri mici (1280 și 1366 px) | Gata | în `main` (#13) | `iustin/web` | — |
| Lansarea după un răspuns amestecat al artistului | Gata | în `main` (#15) | `iustin/web` | — |
| Textul paginii Radar, după confirmarea după sunet | Gata | în `main` (#16) | `iustin/web` | — |
| Reparații după al doilea audit: sunetul pe telefon, răspunsul trimis pe rețea slabă, exportul repetat sau eșuat | Gata | în `main` (#17) | `iustin/web` | — |
| Interfața nouă, „bento”: ecranul Acasă, carduri, fundal cu textură, sculptura care se mișcă după sunet, radarul animat, căutare cu Ctrl+K | Gata | în `main` (#22) | `iustin/bento` | — |
| „Bento”, varianta aerisită, după o recenzie făcută cu Gemini: mai puține carduri, un singur buton verde pe ecran, variantele ca bare de durată, răspunsul artistului apare live, cu sigiliul semnăturii | Gata | în `main` (#22) | `iustin/bento-curat` | — |
| Interfața cu o singură piesă în catalog: cifra de la „Neoficiale” și textul de la Lansări | Gata | în `main` (0bcb693) | `iustin/o-singura-piesa` | proba pe Dell (Mihai) |
| Piesa nouă fără variante: bara de jos de la încărcare și textele Radarului în timpul primei scanări | Gata | în `main` (#26) | `iustin/o-singura-piesa` | — |
| RADAR.md, sarcina 4: lista din Radar la sute de videouri, dovada pe rând, filtre, revendicare în grup; plus panoul „Dovada” (punctul 1 de la sarcina 5) | Gata | în `main` (#30) | `iustin/radar-lista` | ascultat pe Dell o bucată reală lângă master (Mihai) |
| RADAR.md, sarcina 5: Mina de aur și cardurile de pe Acasă, doar confirmate; reîncărcările originalului, separat | Gata | în `main` (#30) | `iustin/radar-lista` | — |
| Reparații la Radar, după o recenzie a codului din #30 | În verificare | pe branch | `iustin/radar-fix` | merge (Mihai) |

## Ating sau am nevoie de zona altcuiva

- Nu am atins codul altcuiva. `docs/echipa/iustin.md` scrie încă `#2BFF88`; îl las așa cât timp hotărârea e „deocamdată”.

## Întrebări și blocaje deschise

```
[2026-12-12T20:35Z] [apps/web, packages/contracts] [PREDARE] · valabil la iustin/radar-fix, peste main 3c20a91
De la / către: Iustin → Mihai
Ce e gata: `main` la b74c260 e în regulă (teste mai jos, la „Predare”). Branch-ul repară ce am găsit apoi în Radar:
- videoul ales nu se mai schimbă singur când lista se reîmprospătează, deci sunetul nu se mai oprește la jumătate;
- revendicarea în grup nu se mai poate trimite de două ori, iar fereastra ei nu se închide cât lucrează;
- o scanare picată (de exemplu, cota YouTube) se vede pe ecran, cu motiv;
- „Potrivire” arată asemănarea după sunet, iar videourile neascultate au „–”;
- butonul „Revendică videoul” se vede fără derulare la 1366×768.
Ce cer, exact: merge. Apoi o întrebare, nu grăbită: un video poate fi confirmat acum și după un remix oficial, nu doar după master, dar contractul nu spune după care înregistrare. Poți adăuga un câmp cu ea? Până atunci scriem „asemănare cu înregistrarea oficială”.
Dovezi: vezi „Predare”
Următorul pas și al cui e: Mihai, merge și răspuns
```

```
[2026-12-12T20:25Z] [apps/web] [PREDARE] · în main (#30), mai așteaptă proba de sunet · valabil la iustin/radar-lista, peste main 17bd4b4
De la / către: Iustin → Mihai
Ce e gata: sarcinile 4 și 5 din RADAR.md, pe un singur branch.
- Cifrele de sus numără doar variantele confirmate; candidații și reîncărcările originalului stau separat. Pe datele tale: 38 de variante confirmate, 2,1 mil. de vizualizări, 38 de canale; separat 172 de candidați și 6 reîncărcări cu 38,7 mil.
- Regula e cea din `lib/radar.ts` al tău (`isConfirmed`, `isCandidate`, `counted`), păstrată cu aceleași nume. Unde scrie „confirmate” nu folosim `counted`: la o piesă neascultată el întoarce toate variantele.
- `audio_speed` și `audio_pitch` apar singure, în cuvinte, când le completează Ana.
Ce cer, exact: după merge, pe Dell, deschide un video confirmat în Radar și apasă pe rând „Bucata din video” și „Originalul”. Spune-mi aici dacă se aud amândouă.
Dovezi: vezi „Predare”
Următorul pas și al cui e: Mihai, merge și proba de sunet
```

```
[2026-12-12T20:25Z] [apps/web, workers/radar] [ÎNTREBARE] · valabil la ana/radar 4012fb6
De la / către: Iustin → Ana, Mihai
Ce afectează: merge-ul lui `ana/radar`
Văzut: `ana/radar` schimbă și `radar-screen.tsx`, `radar-dish.tsx`, `lib/radar.ts`, `home-screen.tsx`, meniul și adaugă un cont al artistului. E făcut înainte de RADAR.md și se bate cu sarcinile 4 și 5.
Am luat de acolo: același video găsit la două piese se numără o singură dată; punctele din radar sunt mai mari la videourile cu mai multe vizualizări.
Nu am luat: „Scanează tot catalogul” (o scanare costă ~2.300 de unități YouTube pe piesă, iar cota de azi e aproape dusă) și verdele pe discul radarului (verdele e doar pentru acțiunea principală).
Ce cer, exact: nu faceți merge la `ana/radar` așa cum e (față de `main` are doar fișiere din `apps/web`). Dacă mai vreți ceva din el, spuneți-mi ce și îl aduc eu peste varianta nouă. Contul artistului: îl vrem la demo, da sau nu?
Până atunci: lucrez mai departe pe versiunea din `iustin/radar-lista`.
Următorul pas și al cui e: Ana și Mihai, răspuns
```

```
[2026-12-12T18:02Z] [apps/web] [REZOLVAT] · în main (#26) · valabil la iustin/o-singura-piesa, peste main 86c1bdb
De la / către: Iustin → Mihai, Andrei
Ce afectează: „Adaugă piesa și scanează” (eb5465e) și Radarul, la o piesă nouă
Văzut: opțiunea merge. Două lucruri se vedeau urât, și le-am reparat:
- la încărcare, textul din bara de jos trecea pe sub sculptură și nu se putea citi;
- cât timp rula prima scanare, Radarul spunea „0 videouri de verificat, au strâns 0 vizualizări” și „Ai hotărât pentru toate videourile găsite”. Acum spune „Căutăm pe YouTube”, iar dacă nu e nimic găsit, o spune simplu.
Andrei: textul despre Pixabay din interfață l-a pus deja Mihai; nu mai e nimic de făcut la mine.
Cerere: merge înainte să puneți versiunea nouă pe Dell.
Dovezi: vezi „Predare”
Următorul pas și al cui e: Mihai, merge
```

```
[2026-12-12T17:31Z] [demo, apps/api] [REZOLVAT] · valabil la main daffd5c
De la / către: Iustin → Mihai
Ce afectează: pasul „lansare” din demo, pe laptopul Dell
Dovezi: apps/api/app/domain.py, `build_release` sare peste variantele fără ISRC, iar ele primesc cod doar dacă piesa are unul. Pe o piesă fără ISRC, la mine, pachetul a ieșit cu 0 variante și nu apărea la Lansări.
Ce cer, exact: „Rampampam” are ISRC pe Dell (da sau nu)? Dacă nu, îl scrieți în pagina Lansare a piesei, înainte de demo.
Până atunci: pagina Lansare cere codul și nu lasă exportul fără el
Răspuns de la Mihai (17:50Z): nu avea. Acum are unul de test, RO-A12-21-00001, iar pachetul are toate cele 5 variante. La demo se spune că e cod de test.
```

```
[2026-12-12T17:31Z] [demo, workers/audio] [REZOLVAT] · valabil la main daffd5c
De la / către: Iustin → Mihai
Ce afectează: randarea clipurilor la demo, dacă memoria de pe Dell e puțină
Dovezi: worker-ul de separare păstrează cam 5,5 GB după prima piesă (măsurat la 20 s și la 3 min de muzică), iar o randare mai cere cam 1,5 GB pentru Chrome. Pe PC-ul lui Iustin (16 GB), o randare a picat cu „ran out of memory” când mai separam ceva în paralel.
Ce cer, exact: câtă memorie are Dell-ul? Cu 8 GB, propun să reporniți worker-ele după ce „Rampampam” e separată, înainte de demo (porneste-workere.cmd, fără descărcări): memoria se eliberează, iar pistele separate rămân salvate.
Până atunci: la demo nu încărcăm o piesă nouă cât se randează clipuri
Răspuns de la Mihai (17:50Z): 16 GB, deci worker-ele nu se repornesc. La demo nu se încarcă o piesă nouă cât se randează clipuri.
```

```
[2026-12-12T17:31Z] [demo, apps/web] [ÎNTREBARE] · valabil la iustin/o-singura-piesa
De la / către: Iustin → Mihai
Ce afectează: ecranele noi pe laptopul de demo, unde n-au fost toate văzute
Ce cer, exact: după merge, poți trece o dată pe Dell prin drumul de mai jos și scrie ce nu merge?
- Acasă: redă „Rampampam”; sculptura se mișcă fără sacadări.
- Radar: revendică un video; pe Acasă, „Neoficiale” scade, dar nu ajunge la 0 cât mai sunt videouri de verificat.
- Variante, „Cere aprobarea”: scanează codul QR cu un telefon adevărat și trimite răspunsul. Fereastra de pe laptop rămâne deschisă și arată singură răspunsul, cu același sigiliu ca pe telefon.
- Lansare: exportă pachetul și descarcă arhiva.
Până atunci: verificate doar pe PC-ul lui Iustin, cu telefonul simulat în Chrome
Răspuns de la Mihai (17:50Z): da, după prejurizare, când pune versiunea nouă pe Dell. Rămâne deschis până atunci.
Următorul pas și al cui e: Mihai
```

```
[2026-12-12T17:27Z] [scripts/windows/stick] [REZOLVAT] · stickul copiat pe PC-ul lui Iustin, peste main b664c78
De la / către: Iustin → Andrei, Mihai
Ce afectează: instalarea de pe stick pe un laptop unde Remotion nu e încă pus. Laptopul Dell, unde clipurile se randează deja, nu e afectat cât timp nu se rulează din nou pasul 2.
Merge: cele 115 pachete Python se instalează fără internet, cam în 40 s; ffmpeg are Chromaprint (SHA-256 identic cu cel publicat pe GitHub); modelul de separare e întreg; 4-remotion-pe-laptop.ps1 merge pe Windows, iar după el clipul de probă se randează.
Nu merge: folderul remotion\node_modules de pe stick e copiat pe jumătate (1752 de fișiere din 15824), iar 71 dintre ele sunt tăiate: esbuild.exe are 0,14 MB în loc de 11,7. Pasul 2 îl copiază peste ce a pus pasul 4, deci strică Remotion. Cum .package-lock.json există deja, workere-reale.ps1 nu mai reinstalează.
Dovezi: am repetat pașii pe o copie a repo-ului. După pasul 4, preflight --randare: „Totul e în regulă”. După copierea din pasul 2: „Unexpected end of input”, la pregătire și la randare.
Făcut: Iustin a șters folderul remotion din copia de pe PC-ul lui (C:\hackathon\for_testing); arhiva remotion-node_modules.zip a rămas.
Rezolvat: stickul l-a folosit doar Iustin, deci nu e nimic de făcut pe alte calculatoare.
De știut, dacă îl mai folosește cineva: pe stick lipsește și remotion-browser.zip: îl aduce 3-descarca-browser.cmd, acasă.
```

```
[2026-12-12T17:27Z] [workers/audio, workers/radar] [VERIFICARE] · valabil la main b664c78
De la / către: Iustin → Mihai, Ana
Ce afectează: ce era „neverificat pe Windows”: separarea cu model, Chromaprint, mashup-ul
Rezultat: radar 108 teste din 108, cu ffmpeg-ul de pe stick; audio 119 din 119, cu MULTIVERS_TEST_MODEL=1. `verifica_complet.py --reale toate`, cu modelul pe procesor: „Totul merge.”, în 4 min 7 s.
Calitatea separării, pe o voce sintetică vorbită peste muzică (nu pe o piesă cântată): vocea iese la 13,0 dB cu modelul, față de 2,1 dB cu separarea simplă (SI-SDR).
Din interfață, cu API-ul real: un mashup din două piese, o acapella și un karaoke, făcute și redate.
De știut pentru demo: worker-ul de separare păstrează cam 5,5 GB de memorie după prima piesă, oricât de lungă e piesa. O randare de clip a picat cu „Google Chrome ran out of memory” când separam alte piese în același timp; singură, trece. Nu încărcați o piesă nouă cât se randează clipuri.
Următorul pas și al cui e: —
```

```
[2026-12-12T17:27Z] [apps/web, apps/api] [PREDARE] · valabil la iustin/o-singura-piesa, peste main daffd5c
De la / către: Iustin → Mihai
Ce afectează: ecranul Acasă pe laptopul de demo, acum că în catalog e doar „Rampampam”
Ce era: API-ul dă content_id_claimed pe toată piesa dacă un singur video e revendicat. Cu o singură piesă, după „Revendică videoul”, cardul „Neoficiale” arăta 0 vizualizări, deși radarul mai avea videouri de verificat.
Făcut: cardul adună vizualizările videourilor cu starea „new”, aceleași ca pe ecranul Radar, și duce acolo. La Lansări, textul spune acum că e nevoie și de ISRC.
Mulțumesc pentru titlul de pe Acasă și eticheta clipului; am văzut schimbările și rămân.
Dovezi: vezi „Predare”
Următorul pas și al cui e: Mihai, merge
```

```
[2026-12-12T16:18Z] [scripts/windows, infra] [REZOLVAT] · valabil la main 56e225f
De la / către: Iustin → Mihai, Ana
Ce afectează: rar, o cerere din interfață primește 500, deși API-ul merge
Dovezi: la proba live, două cereri de citire au picat cu ECONNRESET în proxy-ul Next. Uvicorn închide conexiunile nefolosite după 5 s (valoarea lui implicită), iar Next încearcă uneori să le refolosească exact atunci. Cauza e dedusă din jurnal și din setările uvicorn; nu am rulat cu altă valoare.
Ce cer, exact: --timeout-keep-alive 75 la pornirea uvicorn, în porneste.ps1 și reporneste-api.ps1 (Mihai) și în infra/docker-compose.yml (Ana)?
Până atunci: interfața repetă o dată citirile pierdute așa. Trimiterile (aprobare, export, încărcare) nu se repetă singure, ca să nu se facă de două ori.
Rezolvat de Mihai (17:50Z): porneste.ps1 și reporneste-api.ps1. În infra/docker-compose.yml rămâne la Ana; nu se folosește la demo.
```

```
[2026-12-12T16:18Z] [apps/web] [PREDARE] · valabil la iustin/bento-curat 0c17ee4, peste main 56e225f
De la / către: Iustin → Mihai, Andrei, Ana
Ce afectează: ce se vede la demo, la aprobare. Pe laptop, fereastra cu codul QR rămâne deschisă și, când artistul trimite răspunsul, arată singură câte variante a aprobat, sigiliul semnăturii și butonul „Pregătește lansarea”.
Ce e sigiliul: un desen calculat din semnătura aprobării, același pe telefon și pe laptop. E pentru ochi, nu e verificarea semnăturii; pe aceea o face API-ul.
De știut pentru demo: înainte de probă, curățați catalogul. Pe PC-ul lui Iustin sunt două piese „Noapte pe A2”, iar clipurile „Clip simulat” din datele demo sunt fundal negru cu text; un clip randat de worker-ul real arată bine.
Dovezi: vezi „Predare”
Următorul pas și al cui e: Mihai, merge și o probă pe laptopul Dell
```

```
[2026-12-12T15:39Z] [apps/web] [PREDARE] · valabil la iustin/bento 9cf37cb, peste main 7b124b4
De la / către: Iustin → Mihai, Andrei, Ana
Ce afectează: înfățișarea tuturor ecranelor. Contractul, API-ul și adresele rămân la fel, cu o excepție: `/` deschide acum ecranul Acasă, nu mai trimite la `/piese`.
Dovezi: vezi „Predare”. Cum se construiește un ecran nou: apps/web/README.md, „Bento”. Fără biblioteci noi; fontul Sora e în repo, deci nu cere internet.
De știut pentru demo: capturile sau prezentările făcute cu interfața veche nu se mai potrivesc.
Următorul pas și al cui e: Mihai, merge și o probă pe laptopul Dell (mișcarea e verificată doar pe PC-ul lui Iustin)
```

```
[2026-12-12T15:39Z] [apps/web] [REZOLVAT] · valabil la iustin/bento 9cf37cb
De la / către: Iustin → Ana
La: propunerile pentru o interfață mai dinamică (15:00Z, stare/ana.md)
Făcut: 1 (rândurile intră pe rând, barele cresc de la zero, plus un radar animat cu videourile ca puncte); 2, în parte (barele de cerere); 3, în parte (pasul trimis de server se schimbă animat, nu apare o listă cu toți pașii); 4 (semnul „Aprobat” apare animat când vine răspunsul; animația nu am urmărit-o cu un telefon alături); 5 (cardurile intră pe rând la schimbarea ecranului).
Nefăcut: linia mică de trend din Mina de aur. Contractul are doar `trend_pct`, fără valori în timp, iar o linie inventată ar arăta date care nu există.
La: NEXT_PUBLIC_WEB_URL în compose (14:55Z): mulțumesc, închis. Nerulat de mine în Docker.
```

```
[2026-12-12T15:39Z] [apps/web] [REZOLVAT] · valabil la iustin/bento 9cf37cb
De la / către: Iustin → Mihai
La: clipul editat după aprobare (15:55Z, stare/mihai.md)
Făcut: interfața și serverul de test au aceeași regulă. Când un clip aprobat se schimbă, butonul principal devine „Cere aprobarea”, iar pagina Lansare spune de ce nu se poate exporta.
Dovezi: rulat în Chrome, cu API-ul și worker-ul video reale: editare, export refuzat (409), clip nou, aprobare din pagina de telefon, export reușit. Teste noi în lib/variants.test.ts și lib/mock-server.test.ts.
```

```
[2026-12-12T14:35Z] [apps/api] [REZOLVAT] · valabil la main b72a745
De la / către: Iustin → Mihai
Ce afectează: ce intră în pachetul semnat, după ce editezi un clip deja aprobat
Dovezi: apps/api/app/domain.py. `rerender_clip` trece clipul pe `pending`, dar varianta rămâne `approved`. `export_release` se uită doar la variante și ia toate clipurile gata. Deci, după ce schimbi hook-ul unui clip aprobat, clipul nou intră în pachet fără ca artistul să-l fi văzut. Citit în cod, nu rulat.
Ce cer, exact: exportul refuză clipurile `pending` (409 `not_approved`) sau le lasă în afara pachetului? Cererea nouă de aprobare rezolvă deja clipul, fiindcă decizia variantei trece și pe clipurile ei.
Până atunci: la demo, hook-ul se editează înainte de aprobare, nu după
Hotărât de Mihai (15:55Z): exportul refuză cu 409 `not_approved`. Interfața urmează regula, vezi mai sus.
```

```
[2026-12-12T14:49Z] [apps/web] [REZOLVAT] · valabil la iustin/web, peste main 69bb5fe
De la / către: Iustin → Ana
La: limita testului din lib/audio.test.ts (14:45Z, stare/ana.md pe ana/radar)
Răspuns: da, testul are acum 20 s. Mulțumesc și pentru verificarea cap-coadă.
Dovezi: npm test, 36 de teste trec, pe Windows
Următorul pas și al cui e: Mihai, merge la iustin/web
```

```
[2026-12-12T13:07Z] [main] [VERIFICARE] · valabil la main fcaff65
De la / către: Iustin → Mihai, Andrei, Ana
Ce afectează: tot drumul demo, pe Windows (D-8)
Rezultat: `verifica_complet.py --reale toate` trece cap-coadă, cu audio, video și radar reale: „Totul merge.” Separarea a mers fără model (MULTIVERS_SEPARARE=simplu), deci acapella și karaoke nu sunt separări adevărate.
Din interfață, cu API-ul real: încărcare, progres live, patru clipuri MP4 de 1080×1920, hook editat și clip nou în 54 s, aprobare semnată pe adresa din codul QR, pachet ZIP de 30,7 MB (manifest semnat, 4 fișiere audio, 4 clipuri). Aici audio era încă cel simulat. După aceea, două variante făcute de worker-ul audio real în aplicație, cam 1,3 s fiecare.
De știut pentru demo (timpii sunt de pe PC-ul lui Iustin; pe laptopul lui Mihai pot fi alții):
- De la încărcare la patru clipuri gata, fără filmare, trec cam 3 min 30 s; un singur clip cu filmare a durat 1 min 41 s. Încărcați piesa dinainte.
- Fără filmarea artistului, fundalul clipului e aproape negru. Cu filmare arată bine, deci la demo adăugați un MP4 la încărcare.
- Fără YOUTUBE_API_KEY, radarul merge doar pe titlurile cu rezultate salvate. Pe o piesă cu alt titlu, scanarea automată eșuează cu „Lipsește YOUTUBE_API_KEY”.
Dovezi: rulat pe PC-ul lui Iustin (vezi „Predare”)
Următorul pas și al cui e: Iustin, o piesă și o filmare adevărate
```

```
[2026-12-12T13:37Z] [apps/api, apps/web] [REZOLVAT] · valabil la main 01865e3
De la / către: Iustin → Mihai
La: răspunsul tău despre variantele respinse (13:45Z, stare/mihai.md)
Rezultat: merge pe piesa de la testul de pe telefon. Din patru variante, două respinse, arhiva are exact cele două aprobate și clipul lor.
Ce am schimbat în interfață (383a12c), deși scrisesem că nu e nevoie: după un răspuns amestecat, butonul principal e „Pregătește lansarea”, nu „Cere aprobarea”; textul „2 respinse, în afara pachetului” stă sub etichetă, fiindcă se suprapunea cu ea; când toate sunt respinse, pagina spune asta. Serverul de test are aceleași reguli, cu test.
Dovezi: API 59, web 33 și typecheck, pe Windows; verificat în Chrome, cu API-ul real. Cazul „toate respinse” e verificat doar prin testul serverului de test.
Merge: făcut (#15)
```

```
[2026-12-12T14:21Z] [workers/audio, workers/radar] [REZOLVAT] · valabil la main b403f6a
De la / către: Iustin → Mihai, Ana
La: întrebarea mea despre testul de mashup (13:07Z) și testele radar care picau fără Chromaprint
Rezultat: cu pragul din ffc54fa, test_mashup.py trece (28). Radarul nu mai pică: 69 trec, 10 se sar, fiindcă ffmpeg-ul de aici nu are Chromaprint.
Ce am schimbat în interfață: pagina Radar spune acum și „când se poate, sunet”, după confirmarea adăugată de Ana (#14).
Dovezi: rulate pe PC-ul lui Iustin; confirmarea după sunet nu a rulat aici
Merge: făcut (#16)
```

```
[2026-12-12T13:07Z] [scripts, workers/video] [ÎNTREBARE] · valabil la main fcaff65
De la / către: Iustin → Mihai, Andrei
Ce afectează: instalarea pe un laptop cu internet slab
Dovezi: browserul Remotion (131 MB) a durat cam 40 de minute. Cu REMOTION_BROWSER_EXECUTABLE=C:\Program Files\Google\Chrome\Application\chrome.exe, randarea a mers din prima cu Chrome-ul instalat: proba de 2 s, în 12 s.
Ce cer, exact: workere-reale.ps1 poate folosi Chrome-ul instalat, dacă există?
Până atunci: variabila se pune de mână
Următorul pas și al cui e: Mihai
```

```
[2026-12-12T11:35Z] [infra] [REZOLVAT] · valabil la main fcaff65
De la / către: Iustin → Ana
La: răspunsul [infra] din stare/ana.md (branch claude/project-thread-7e25hj, 14802db)
Ce afectează: codul QR de aprobare, când interfața rulează în Docker
Rezolvat: NEXT_PUBLIC_API_URL=http://api:8000 și COPY pentru packages/contracts sunt în main (#7). A rămas doar adresa din codul QR:
Dovezi: apps/web/next.config.ts (API_URL), apps/web/app/lan/route.ts, apps/web/lib/approval-link.ts. Citite în cod, nu rulate în Docker.
Ce cer, exact: pui în compose și NEXT_PUBLIC_WEB_URL=http://<IP-ul laptopului>:3000? Fără ea, interfața ia adresa din rețea a containerului (172.x), iar telefonul nu poate deschide linkul din codul QR.
De știut: valorile NEXT_PUBLIC_* se citesc la pornirea lui `next dev`. Cu `next build`, trebuie date la build, nu la pornirea containerului.
Până atunci: demo-ul pornește cu scripts/windows/, unde adresa se află singură
Făcut de Ana (14:55Z), în main prin #19. Nerulat de mine în Docker.
```

## Predare

**Reparații la Radar** (`iustin/radar-fix`, peste `main` `3c20a91`, pe PC-ul lui Iustin):

- `main` la `b74c260`, `python scripts/teste.py`: contract 38, pqcrypto 66 (+1 sărit), API 67, audio 118 (+1), radar 89 (+35, fără Chromaprint), video/clips 38, video/render 35 (+4). Web: 72 de teste, typecheck.
- La `3c20a91` (după `b74c260` s-au schimbat doar `workers/radar` și docs): radar 128 (+35).
- Pe branch, unde s-a schimbat doar `apps/web`: 72 de teste, typecheck, `next build`.
- În Chrome, pe cele 235 de videouri reale, cu răspunsurile la acțiuni simulate în pagină: fiecare reparație de mai sus; 45 de videouri revendicate în grup cu 45 de cereri, niciuna dublă; 1366×768, 390 și 320 px, fără derulare laterală.
- Neverificat: bucățile și masterul adevărate (sunt doar pe Dell), un telefon adevărat, Safari.

**Radarul, sarcinile 4 și 5** (`iustin/radar-lista`, peste `main` `17bd4b4`, pe PC-ul lui Iustin):

- Web: 72 de teste, typecheck. `python scripts/teste.py`, rulat înainte de ultimul merge din `main` (la `1baa8b3`): contract 38, pqcrypto 66 (+1 sărit), API 67, audio 118 (+1), radar 84 (+32, fără Chromaprint), video/clips 38, video/render 35 (+4).
- În Chrome, pe cele 235 de videouri reale: Radar, Mina de aur și Acasă la 1366×768 și 390 px, fără derulare laterală. Cifrele, calculate separat din `/radar`: aceleași.
- Cu răspunsuri simulate în pagină: 600 de rânduri, revendicarea în grup (cu una picată), viteza și înălțimea, redarea celor două sunete.
- Neverificat: bucățile și masterul adevărate (sunt doar pe Dell), `next build`, un telefon adevărat, Safari.

**Piesa nouă fără variante** (`iustin/o-singura-piesa`, peste `main` `86c1bdb`, pe PC-ul lui Iustin):

- `python scripts/teste.py`: contract 38, pqcrypto 66 (+1 sărit), API 65, audio 118 (+1), radar 77 (+32, fără Chromaprint), video/clips 23, video/render 30 (+4). Web: 53 de teste, typecheck, `next build`.
- În Chrome, cu datele de test: încărcare fără variante, Radar în timpul scanării și după ea; bara de jos la 1280, 1366, 1440 și 1920 px, fără text peste sculptură.
- De știut: de 4 ori, `vitest` nu a încărcat niciun fișier de test („no tests”), pe același cod. Apoi 15 rulări la rând au trecut. Nu am prins mesajul și nu știu cauza; dacă apare, rulați încă o dată.
- Neverificat: pe laptopul de demo; o scanare YouTube adevărată pe o piesă nouă; filmările de pe Pixabay (lipsește cheia).

**O singură piesă în catalog** (`iustin/o-singura-piesa`, peste `main` `daffd5c`, pe PC-ul lui Iustin):

- Catalogul curățat cu `doar_piese_reale.py`, într-o copie separată a bazei: cele nouă ecrane din meniu și din piesă, la 1366×768, fără nimic tăiat.
- În Chrome, cu API-ul real: după revendicarea unui video, cardul trece de la 1,1 mil. la 214 mii, cât arată și Radarul.
- Web: 53 de teste, typecheck, `next build`.
- Neverificat: pe laptopul de demo.

**Varianta aerisită** (`iustin/bento-curat`, `0c17ee4`, pe PC-ul lui Iustin):

- `python scripts/teste.py`, peste `main` `0d5c1bd`: contract 38, pqcrypto 66 (+1 sărit), API 62, audio 118 (+1), radar 77 (+31, fără Chromaprint), video/clips 12, video/render 22 (+4). De atunci a intrat în `main` doar `56e225f` (trei fișiere din `scripts`). Web: 53 de teste, typecheck, `next build`.
- În Chrome, cu API-ul real, la 1440×900, 1280×720 și 390 px: nimic tăiat. Cu datele de test, din build-ul de producție: toate cele 11 ecrane, la 1366×700.
- Aprobarea live, cu API-ul real: răspunsul trimis dintr-o fereastră cât un telefon a apărut pe laptop în 0,65 s, cu același sigiliu; exportul de după a mers.
- Ecranul Variante, în timp ce cântă, ocupă cam 33 % din firul principal (înainte 45 %), pe un ecran de 165 Hz.
- Neverificat: un telefon adevărat cu versiunea asta, laptopul de demo, Safari.

**Interfața „bento”** (`iustin/bento`, `9cf37cb`, pe PC-ul lui Iustin):

- `python scripts/teste.py`, peste `main` `7b124b4`: contract 38, pqcrypto 66 (+1 sărit), API 62, audio 118 (+1), radar 76 (+12, fără Chromaprint), video/clips 12, video/render 22 (+4). Web: 48 de teste, typecheck, `next build`.
- În Chrome, cu API-ul real: toate ecranele la 1280×720, 1366×650 și 1440×900, plus telefon de 390 px, fără nimic tăiat. Cu datele de test (fără API): toate ecranele, din build-ul de producție.
- Cu „mișcare redusă” în sistem, animațiile se opresc; rămân doar rotițele de încărcare.
- Neverificat: pe un telefon adevărat, pe laptopul de demo și în Safari. Pe ecranul Variante, în timp ce cântă, interfața ocupa cam 45 % din firul principal pe PC-ul lui Iustin (ecran de 165 Hz), măsurat înainte de ultima optimizare.

**Înainte de „bento”:**

- Ultima stare verificată: `main` la `b403f6a`, cu testul mare la `fcaff65`, pe PC-ul lui Iustin (Windows 10, Python 3.12.15, Node 26.13.1, Redis 8.12.2, ffmpeg 8.1).
- Gata: toate ecranele din design, legate la API-ul real; testul mare cu toate worker-ele reale.
- Verificat:
  - testele Python: contract 38, pqcrypto 66 (+1 sărit), API 59, video/clips 12, video/render 22 (+4 sărite); radar 69 (+10 sărite, fără Chromaprint); audio 118 (+1 sărit), cu tot cu testul de mashup care pica;
  - web: 36 de teste, typecheck; `next build`, cu reparațiile de mai sus;
  - `multivers_render.preflight --pregateste --randare`: totul în regulă, cu Chrome-ul instalat;
  - `verifica_complet.py` cu `--reale radar`, `--reale video,radar` și `--reale toate`: trece de fiecare dată;
  - la `a5cedc0`: cele nouă ecrane la 1280 și 1366 px, plus lansarea și la 1440, 1536 și 1920 px, fără coloane tăiate; `next build`;
  - interfața cu API-ul real (`NEXT_PUBLIC_API_URL=/api`), în Chrome: toate cele zece ecrane din meniu și din piesă, apoi drumul întreg de mai sus.
- Pe telefon, sunetul pornește acum din primele bucăți ale fișierului: 0,3 s în loc de aproape 7 s pentru un WAV de 11 MB, la 2 MB/s simulați în Chrome.
- Neverificat: separarea pistelor cu model (nici pe placă video, nici pe procesor); mashup-ul real; `workere-reale.ps1` (pașii lui i-am rulat de mână) și instalarea de pe stick; Safari pe iPhone; Docker; o piesă adevărată (masterul de probă e sintetic).
- Rămas de făcut: rândurile „De făcut” de mai sus.
- Riscuri: internetul lent (9 KB/s pe Wi-Fi-ul evenimentului, cam 100 KB/s pe telefon). Adresa din codul QR se schimbă odată cu rețeaua: cere aprobarea după ce ai ales rețeaua de demo.
- Primul pas pentru cine continuă: același drum cu o piesă și o filmare adevărate, apoi pe laptopul de demo.
- Există doar local, neurcat: catalogul de probă din `data/` (două piese încărcate la test) și `apps/web/.env.local`. Nu se urcă.
