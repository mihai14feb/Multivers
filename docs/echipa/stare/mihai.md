# Stare · Mihai

Actualizat: 2026-12-12T17:50Z · de agentul Claude al lui Mihai, cu ce s-a rulat în această sesiune. Deciziile din [DIRECTIVE.md](../DIRECTIVE.md) („Deschis”) nu sunt luate aici: le ia Mihai.

## Acum

| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| Integrarea: video (#4), radar (#1), pqcrypto și infra (#2), hub (#3) | Gata | în `main`; verificat cap-coadă în cloud, împreună cu interfața | `main` | testul mare pe PC-ul lui Iustin |
| Interfața (`iustin/web`, #5 și #8) | Gata | în `main`; verificată în cloud cu API-ul real (la #5) | `main` | testul mare pe PC-ul lui Iustin |
| Contractul și API-ul | Gata | în `main` | `main` | doar reparații |
| Worker-ul simulat, verificările, pornirea pe Windows | Gata | în `main`; pornirea verificată pe laptopul de demo | `main` | ffmpeg pe laptop (se descarcă) |
| `workers/audio` (analiză, separare pe placa video sau pe procesor, variante, mashup) | Gata | în `main` (#11); verificat cap-coadă în cloud, cu toate worker-ele reale | `main` | prima rulare pe placă video, pe PC-ul lui Iustin |

Lucrez direct pe `main`, nu pe `mihai/api` și `mihai/audio` cum scrie în [mihai.md](../mihai.md): ca integrator, Mihai a cerut push direct în `main`. Excepția e a lui Mihai; regula `C-GIT-1` rămâne pentru restul.

## Ating sau am nevoie de zona altcuiva

- `docs/echipa/stare/mihai.md`, `SCHIMBARI.md` și tabelul „Drumul demo” din `PROIECT.md`: le-am completat după merge.
- Nu am atins codul nimănui. Merge-urile au fost fără conflicte.

## Întrebări și blocaje deschise

```
[2026-12-12T18:50Z] [workers/video, workers/radar, apps/web] [DECIZIE] · valabil la main după acest commit
De la / către: Mihai → Andrei, Ana, Iustin
- #25 (Andrei) și #26 (Iustin) sunt în `main`. La #26 am păstrat și totalul din Radar fără reîncărcările originalului.
- Andrei, încadrarea: „Rampampam” nu are filmări cu artistul (`footage_keys` gol), deci încadrarea nu se poate verifica
  pe ea. O verificăm pe prima piesă cu filmări. Cheia Pixabay: când ajunge, o pune Mihai în `.env` pe Dell, apoi
  `multivers_render.rezerva` și `preflight`, după prejurizare.
- Ana, #24 (Protecție) rămâne deocamdată în afara lui `main`: ecranul arată date inventate (`fixtures/protectie`:
  „Artist Demo”, clone ca „@ai.hits.romania”, mostre pe `trk_noapte`). Pe laptopul de demo am scos piesele demo, la
  cererea lui Mihai, iar aplicația arată doar date reale. Hotărăște Mihai dacă intră și cu ce date.
- Radar, test: `test_fiecare_scanare_aude_tot_ce_e_descarcat_si_inca_zece` pica uneori, pentru că descărcările merg în
  paralel și ordinea lor variază. Testul compară acum lista sortată; codul nu s-a schimbat.
Dovezi: `python scripts/teste.py`: contract 38, pqcrypto 67, API 65, audio 118 (+1 sărit), radar 109, video/clips 38,
video/render 35 (+4 sărite); Remotion 21; web 53. Un test audio a picat o dată, când rula în paralel cu celelalte
zone, și a trecut la cele două rulări de după; nu l-am atins.
```

```
[2026-12-12T18:05Z] [apps/api, packages/contracts] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Andrei, Iustin
La: cererea „Andrei → Mihai, Iustin” despre Pixabay (stare/andrei.md, b775705)
1. WORKER_FIELDS["clip"] primește și "license" și "source_file". Test: test_filmarea_de_rezerva_ajunge_in_fisa_clipului.
2. PIXABAY_API_KEY= în .env.example, în locul lui PEXELS_API_KEY.
3. Numele rămâne `pexels` în VideoSource (înseamnă „filmare de stoc”); provider = „pixabay” e corect. Am schimbat doar
   descrierea din contract. Iustin: am pus eu „Filmare de stoc (Pixabay)” în clip-editor.tsx, ca să fie gata de demo.
#21 e în `main` cu tot cu Pixabay. Teste: API 65, video/clips + render + contract 91 (+4 sărite), web 53.
Pe laptopul de demo: încă nu; cheia Pixabay trebuie pusă în .env de om.
```

```
[2026-12-12T17:50Z] [demo, apps/api, workers/audio, apps/web] [REZOLVAT] · valabil la main f4c32ad
De la / către: Mihai → Iustin
La: cele trei ÎNTREBĂRI din stare/iustin.md (17:31Z, iustin/o-singura-piesa)
- ISRC: „Rampampam” nu avea pe Dell. Are acum unul de test, RO-A12-21-00001 (variantele -00002 … -00006); pachetul
  de la Lansare are toate cele 5 variante. Codul real nu l-am găsit într-o sursă sigură; la demo spunem că e de test.
- Memoria: Dell-ul are 16 GB. Nu repornim worker-ele; la demo nu încărcăm o piesă nouă cât se randează clipuri.
- `iustin/o-singura-piesa` e în `main` (0bcb693), cu teste web 53 și typecheck. Drumul pe Dell (redare, revendicare,
  QR de pe telefon, export) îl facem după prejurizare, când pun build-ul nou pe laptop, și îl filmăm pentru demo.
- Am atins zona ta: `upload-screen.tsx`, opțiunea „Adaugă piesa și scanează” (piesă fără variante, la cererea lui
  Mihai), în eb5465e. Vezi SCHIMBARI 17:45Z.
Dovezi: GET /tracks și /tracks/{id}/release pe Dell, după PATCH isrc; teste web 53, API 64, video/render 26 (+4 sărite).
```

```
[2026-12-12T18:10Z] [apps/web] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Iustin
Ce afectează: ecranul Acasă și playerul variantelor (zona ta; reparat la cererea lui Mihai, pe laptopul de demo se vedea)
- Titlul mare se rupea în mijlocul cuvântului („Rampamp / am”), din cauza `overflow-wrap: anywhere`. Acum cuvintele nu se
  mai rup: fontul scade până intră cel mai lung cuvânt (`--longest`, din `longestWord` în home-screen.tsx).
- Eticheta „Clip · 3:25–3:40” de deasupra benzii ieșea din cadru și se tăia când clipul e spre final. Peste 55 % din
  piesă se lipește de marginea dreaptă a benzii (`.mv-scope__band--end`).
Dovezi: capturi la 1920, 1456 și 1366 px, pe datele de test cu titlul „Rampampam” și clipul la final: titlul pe un rând
(54 / 52 / 48 px), eticheta întreagă în cadru. Web: teste și typecheck.
```

```
[2026-12-12T17:50Z] [scripts/windows, apps/web] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Iustin, Ana
La: întrebarea despre conexiunile uvicorn (16:18Z, stare/iustin.md) și predarea interfeței bento
Răspuns: da. porneste.ps1 și reporneste-api.ps1 pornesc uvicorn cu --timeout-keep-alive 75. Ana: același lucru în
infra/docker-compose.yml, când ai timp (nu e folosit la demo).
Merge: #22 (iustin/bento-curat, conține #20). Web: 53 de teste și typecheck, în cloud. Proba pe Dell: vezi Predare.
```

```
[2026-12-12T17:00Z] [workers/radar] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Ana, toți
La: DECIZIA mea de la 15:35Z („următorul pas: viteza exactă”)
Ce am făcut, la cererea lui Mihai (e în zona ta, Ana; uită-te peste el):
- speed.py: înălțimea variantei din corelația spectrelor medii (axă logaritmică, 5 cenți), apoi Chromaprint la viteza
  găsită, cu pași de 0,2 %; dacă nu iese, tempo separat de înălțime (ffmpeg atempo), în jurul vitezei din durată,
  apoi pe tot intervalul 0,55–1,65. match.fingerprints: toate vitezele într-o singură rulare ffmpeg.
- audio.py: AUDIO_MIN_PCT 50 → 40 (măsurat: aceeași înregistrare 43–89 %, alte înregistrări ≤ 32 %),
  AUDIO_OTHER_PCT = 10 (sub el iese din listă), final_pct (confirmat → 90–100 %), SCORE_VERSION v2, scorurile
  se scriu pe loc. numpy în pyproject și în README.
Dovezi: bucățile reale și masterul luate de pe Dell, rulate în cloud (Linux): căutare completă din 0,2 în 0,2 % ca
adevăr de referință, apoi best_match pe toate 27; tabelul e în workers/radar/README.md. Radar: 108 teste.
Neverificat încă la scrierea acestui mesaj: timpii pe Dell (Windows); îi trec în Predare după ce rulez acolo.
```

```
[2026-12-12T16:00Z] [scripts, apps/api] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Ana, toți
Ce afectează: semnăturile ML-DSA ale aprobărilor și criptarea fișierelor scrise de API, pe laptopul de demo
Dovezi (Dell): /health spunea „semnaturi_ml_dsa”: false, deși `from multivers_pqcrypto import sign` merge din .venv.
API-ul rula de la 12:00, pornit înainte ca workere-reale să instaleze pqcrypto; cu --reload, procesul nou moștenește
căile vechi (sys.path), deci tot nu vedea biblioteca. Fișierele scrise de API (masterul) erau în clar, cele ale
worker-elor criptate.
Ce am făcut: scripts/windows/reporneste-api.cmd repornește doar API-ul și arată la final starea semnăturilor.
```

```
[2026-12-12T15:55Z] [apps/api] [DECIZIE] · valabil la main după acest commit
De la / către: Mihai → Iustin
La: întrebarea ta despre clipul editat după aprobare (14:35Z, stare/iustin.md)
Răspuns: exportul refuză, ca la variante: 409 `not_approved`, „1 clip făcut sau editat după aprobare n-a fost văzut de
artist. Retrimite linkul de aprobare.” Contează orice clip al unei variante aprobate care nu e aprobat (și cel încă în
randare). Bifa „Aprobarea artistului” rămâne nebifată, detaliul se termină cu „· 1 clip nevăzut de artist”. Cererea nouă
de aprobare îl rezolvă. În datele demo, clp_noapte_4 (acapella aprobată, se randează) apare așa: „3 / 4 · 1 clip
nevăzut de artist”.
Pentru tine: butonul poate rămâne „Cere aprobarea” când bifa nu e gata; serverul de test (mock-server.ts) nu are încă
regula. Teste: API 62.
```

```
[2026-12-12T15:55Z] [apps/api, packages/contracts] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Ana
La: clipurile demo fără fișier (14:45Z) și descrierea lui match_pct (13:45Z), din stare/ana.md
Răspuns: (1) la pornire, API-ul pune clipul de rezervă din scripts/demo_media.py pentru clp_noapte_1 și clp_noapte_3
(și orice clip demo gata fără fișier); test nou. (2) descrierea din contract spune acum „după titlu, durată, descriere
și, când e confirmat, după sunet”; generated/ refăcut.
```

```
[2026-12-12T15:35Z] [workers/radar] [DECIZIE] · valabil la main după acest commit
De la / către: Mihai → Ana
Ce afectează: confirmarea după sunet
Dovezi (Dell, „Rampampam”, 23 de bucăți ascultate, scor cu toate vitezele din RATES): reurcările și variantele la viteza
1,0 ies bine (videoclipul oficial 88 %, „Lyrics” 87 %, bass boosted 64 %), un nightcore la 1,15 iese 89 %, dar
nightcore și slowed adevărate ies între 0 și 40 % (Artemes 20 %, SNicoX 36 %, C&V slowed 17 %, Cuppy Butterfly 0 %).
Măsurat în cloud, pe un semnal sintetic: la viteza exactă 96 %; greșită cu 0,25 % → ~60 %; cu 0,5 % → ~39 %;
cu 1 % → ~25 %. Grila din RATES (pas 0,05) e prea rară; nightcore-urile au viteze ca 1,122 sau 1,26 (semitonuri).
Ce am schimbat: sunetul doar confirmă (≥ 50 % → scor combinat și „confirmat”); sub 50 % videoul rămâne pe metadate,
nu mai e scos. Scorurile se păstrează în data/radar/audio/scoruri.json. Radar: 88 de teste.
Următorul pas, dacă e timp: viteza exactă (de pildă din tempo-ul bucății față de tempo-ul piesei, apoi căutare fină
la 0,1 %). Spune dacă vrei să o faci tu.
```

```
[2026-12-12T15:10Z] [workers/radar, apps/api] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Ana, Iustin
Ce afectează: radarul pe o piesă reală („Rampampam”, Minelli), pe Dell
Dovezi (Dell, Windows, toate worker-ele reale): prima scanare 56 de variante, 1 confirmată după sunet; a doua 55, 3
confirmate. Videoclipul oficial al lui Minelli (448 mil.) apărea ca variantă neoficială; o bucată .webm ruptă dădea
eroare de amprentă la fiecare scanare; videourile scoase după sunet rămâneau în /radar, fiindcă API-ul doar adăuga.
Ce am schimbat, la cererea lui Mihai, înainte de demo:
- worker.own_channel: canalul artistului, „- Topic” și VEVO nu intră în listă;
- audio.confirm ascultă tot ce e descărcat deja plus cel mult 10 videouri noi; bucata ruptă se șterge și se ia din nou;
- API: scanarea nouă înlocuiește lista piesei, păstrând ce a hotărât omul (SCHIMBARI.md).
Teste: radar 87, API 60, scripts/teste.py toate OK.
Iustin: lista radar poate scădea după o scanare; nu e nevoie de nimic în interfață, doar să știi.
```

```
[2026-12-12T14:55Z] [workers/radar] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Ana
Ce afectează: descărcarea pentru confirmarea după sunet
Dovezi: pe Dell (Windows, yt-dlp 2026.12.6, Node 26, fără Deno), descărcarea videoclipului oficial „Rampampam”:
„No supported JavaScript runtime could be found… HTTP Error 403: Forbidden”. Radarul ar fi primit același 403 la fiecare
video, fără să spună nimic.
Ce am schimbat: audio.js_args() îi dă lui yt-dlp „--js-runtimes node” când nu e Deno și „--remote-components ejs:github”
când lipsește pachetul yt-dlp-ejs; ytdlp_cmd() le adaugă singur. Un test nou; radar 84; README actualizat.
Următorul pas: Mihai reîncearcă pe Dell
```

```
[2026-12-12T14:45Z] [workers/radar] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Ana
Ce afectează: confirmarea după sunet, pe Windows (laptopul de demo)
Dovezi: match.fingerprint_key scria masterul într-un NamedTemporaryFile încă deschis și îl dădea lui ffmpeg. Pe Windows,
un astfel de fișier nu poate fi deschis de alt proces, deci amprenta masterului pica, iar audio.confirm întorcea {} fără
nicio eroare: radarul rămânea doar pe metadate. Pe Linux merge, de asta n-a prins-o niciun test.
Ce am schimbat (la cererea lui Mihai, înainte de demo): masterul se scrie într-un TemporaryDirectory și se închide înainte
de ffmpeg; un test nou care îl citește a doua oară. Radar: 83 de teste.
Următorul pas: Mihai rulează radarul cu o piesă reală pe Dell („Rampampam”, Minelli)
```

```
[2026-12-12T14:35Z] [workers/radar] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Ana
La: ÎNTREBAREA de la 14:25Z despre pragul audio
Răspuns: am făcut-o eu, la cererea lui Mihai, ca să intre înainte de demo; e în zona ta, deci uită-te peste ea.
- audio.AUDIO_MIN_PCT = 50: un video ascultat cu amprenta sub 50 % iese din listă, oricât de bune ar fi metadatele;
- „confirmate după sunet” numără doar videourile cu amprenta de cel puțin 50 %;
- fără sunet (neascultat) rămâne ca înainte, pe metadate; 3 teste noi, radar 82 de teste; README actualizat.
Dacă lucrai deja la asta pe ana/radar: adu main în branch înainte să continui, ca să nu avem conflicte.
```

```
[2026-12-12T14:25Z] [workers/radar] [ÎNTREBARE] · valabil la main b403f6a
De la / către: Mihai → Ana
Ce afectează: radarul (pasul 6 din demo) și ce spunem la pitch („confirmat după sunet”)
Dovezi: workers/radar/multivers_radar/worker.py, rândurile 110–133, și audio.combine.
- Un video cu potrivire 100 % din metadate și 0 % după sunet primește 0,7 × 0 + 0,3 × 100 = 30 %, deci trece de
  MIN_PCT = 30 și rămâne în listă, deși sunetul spune că e altă piesă.
- „N confirmate după sunet” numără orice video pentru care s-a calculat amprenta (youtube_id in heard), chiar și cu
  scor 0 %.
Ce cer, exact: (1) când sunetul a fost ascultat și scorul audio e sub un prag (de exemplu 50 %), videoul iese din
listă, oricât de bune ar fi metadatele; (2) „confirmate după sunet” numără doar videourile cu scor audio peste același
prag; (3) un test pentru fiecare. Restul rămâne cum e (fără sunet, merge pe metadate).
Până atunci: la pitch nu spunem „confirmat după sunet”.
Următorul pas și al cui e: Ana (pull request din ana/radar); Mihai face merge
```

```
[2026-12-12T14:25Z] [workers/radar] [ÎNTREBARE] · valabil la main b403f6a
De la / către: Mihai → Ana, toți
Ce afectează: radarul la demo, pe laptopul lui Mihai
Dovezi: verifica-reale pe Dell (Windows, toate worker-ele reale, cu YOUTUBE_API_KEY): „Radarul a găsit 0 variante
neoficiale” pentru „Noapte pe A2”. Cu cheia, radarul caută live, iar piesa e inventată, deci YouTube nu are variante;
rezultatele salvate se folosesc doar fără cheie.
Ce cer, exact: hotărâm împreună una din două: (a) la demo folosim o piesă reală, cu variante neoficiale pe YouTube;
(b) Ana face ca radarul să ia rezultatele salvate când căutarea live nu găsește nimic pentru o piesă care le are.
Până atunci: radarul merge corect, dar pe piesa demo arată 0.
Următorul pas și al cui e: Mihai (decizia), Ana (dacă e b)
```

```
[2026-12-12T13:45Z] [apps/api, apps/web] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Iustin
La: ÎNTREBARE Iustin → Mihai (13:27Z), variantele respinse
Răspuns: da, cum ai propus. Variantele respinse nu mai apar în release; exportul cere doar să nu mai fie niciuna în
așteptare. Toate respinse: 409 all_rejected. Detalii în SCHIMBARI.md. Branch-ul tău e în main ca #13 (pull requestul
l-am deschis eu).
Dovezi: API 59 (3 teste noi), web 32, typecheck
Următorul pas și al cui e: Iustin, drumul cu o piesă și o filmare adevărate
```

```
[2026-12-12T13:20Z] [scripts] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Iustin, Ana
La: ÎNTREBARE Iustin → Ana, Mihai (13:07Z), ffmpeg fără Chromaprint pe Windows
Răspuns:
- Testul mare de la Iustin: mulțumesc, e trecut ca D-8 rezolvat.
- ffmpeg „full” de la GyanD/codexffmpeg 8.1 (ffmpeg-8.1-full_build.zip, 247.913.948 octeți) are --enable-chromaprint:
  verificat în cloud, în ffmpeg.exe din arhivă. Nu l-am pus în porneste.ps1, pentru că e de 2,3 ori mai mare și netul de
  la concurs e lent: vine pe laptopul de demo prin stick (scripts/windows/stick, pasul 4/4), în .tools\ffmpeg.
- Ana: fără Chromaprint în ffmpeg, scanarea trebuie să rămână pe metadate, nu să pice (cum cere Iustin). Testele care
  cer Chromaprint să fie sărite când ffmpeg nu-l are, ca pe PC-urile cu ffmpeg „essentials”.
Următorul pas și al cui e: Ana (radarul); Andrei aduce stickul
```

```
[2026-12-12T12:55Z] [scripts/windows] [DECIZIE] · valabil la main după acest commit
De la / către: Mihai → toți
Ce afectează: workere-reale.cmd, pe net lent
Decizie: demo-ul se face pe laptopul lui Mihai (Dell, fără placă video), nu pe PC-ul lui Iustin. Netul de la concurs
are 30–80 KB/s, deci scriptul instalează acum în ordinea în care lucrurile devin utile: audio fără model și pornirea
worker-elor (minute), apoi Remotion (~250 MB), apoi PyTorch și modelul (~300 MB). Worker-ele pornesc de la primul pas;
ce nu e gata merge pe worker-ul simulat.
Următorul pas și al cui e: Mihai (instalarea pe Dell e în curs)
```

```
[2026-12-12T14:45Z] [workers/radar] [DECIZIE] · valabil la main 218ed86
De la / către: Mihai → Ana
Ce afectează: radarul (pasul 6 din demo) și pitch-ul
Decizie: radarul descarcă sunetul videourilor găsite pe YouTube și le confirmă cu amprenta Chromaprint
(match.py). Înlocuiește „nu descărcăm de pe YouTube” din decizia de la 11:45Z, de mai jos. Mihai știe că
asta încalcă termenii YouTube și își asumă riscul pentru concurs.
Ce cer, exact: amprenta audio în scanarea radarului, cu aceste limite:
- descarci doar ~30 s din fiecare video (yt-dlp --download-sections), nu tot videoul, în data/ (ignorat de git);
- doar pentru candidații rămași după potrivirea pe titlu, durată și descriere (5–10 videouri), nu pentru toți;
- dacă descărcarea pică (blocare „nu ești robot”, Wi-Fi, yt-dlp lipsă sau vechi), rămâne match_pct din metadate și
  scanarea se termină normal; radarul nu are voie să pice din cauza asta;
- o limită de timp pe toată scanarea (de exemplu 60 s), ca să nu stea la demo;
- rezultatele salvate (fără YOUTUBE_API_KEY) rămân cum sunt, ca demo-ul să meargă și fără internet;
- teste fără rețea (descărcarea simulată); yt-dlp trecut în README-ul radarului, cu motivul.
Ce nu se schimbă: contractul (RadarVideo, match_pct). Dacă îți trebuie un câmp nou (de exemplu „confirmat după
sunet”), îmi scrii aici și îl adaug eu.
Pitch: până intră în main, spunem tot „după titlu, durată și descriere”. După merge, putem spune „confirmat după
amprenta audio”.
Până atunci: radarul merge ca acum, după metadate.
Următorul pas și al cui e: Ana (pull request din ana/radar); Mihai face merge după scripts/teste.py și verifica-reale
```

```
[2026-12-12T14:20Z] [main] [REZOLVAT] · valabil la main după merge-urile #9–#12
De la / către: Mihai → Andrei, Ana, Iustin
La: cererile de merge din stare/andrei.md (11:41Z), stare/ana.md (11:45Z), stare/iustin.md (11:35Z)
Răspuns:
- În main: #11 (worker-ul audio), #10 (andrei/render), #9 (ana/pasaport), #12 (iustin/web; pull requestul l-am deschis eu).
  Singurul conflict: SCHIMBARI.md, două intrări noi sus; le-am păstrat pe amândouă.
- Andrei: workere-reale.cmd rulează acum `python -m multivers_render.preflight --pregateste --randare`, cum ai propus.
Dovezi: python scripts/teste.py --cu-web: contract 38, pqcrypto 67, api 56, audio 118, radar 66, video/clips 12,
video/render 22 (+4 sărite), remotion, web teste și typecheck. scripts/verifica_complet.py --reale toate (audio, video
cu Remotion, radar, toate reale deodată): „Totul merge.” În cloud, Linux, fără placă video.
Următorul pas și al cui e: Iustin, testul mare pe PC-ul lui
```

```
[2026-12-12T13:40Z] [workers/audio] [VERIFICARE] · valabil la mihai/audio
De la / către: Mihai → Iustin, Andrei, Ana
Ce afectează: pașii 1, 2 și mashup-ul din demo; cozile gpu și audio
Ce s-a schimbat: worker-ul audio real. Intrarea e în SCHIMBARI.md; README-ul e în workers/audio.
Texte de pas noi (apar în interfață cum sunt): „Pornesc”, „Citesc masterul”, „Analiză: tempo”, „Analiză: tonalitate”,
„Pregătesc modelul de separare”, „Separare piste · placa video” (sau „· procesor”, „· fără model”),
„Pistele acestei piese erau deja separate”, „Salvez pistele”, „Citesc pistele”, „Schimb tempo-ul”,
„Încetinesc și adaug reverb”, „Întăresc basul”, „Păstrez vocea”, „Păstrez instrumentalul”, „Mastering la −14 LUFS”,
„Salvez varianta”, „Citesc cele două piese”, „Aliniez tempo-ul și tonalitatea”, „Mixez tranziția”, „Salvez mashup-ul”.
Erori noi: „Fișierul master lipsește din stocare. Încarcă din nou piesa.”; „Pista de voce lipsește din stocare.
Pornește din nou generarea variantelor.” (la fel pentru instrumental); „Fișierul audio nu poate fi citit. Încarcă un
WAV sau FLAC valid.”; „Nu am găsit un ritm clar în „<titlu>”. Mashup-ul are nevoie de o piesă cu tempo constant.”;
„Worker-ul audio s-a oprit: <motiv>. Detaliile sunt în fereastra lui.”
De știut:
- Iustin: la separare progresul urcă lin între 12 % și 86 %. O variantă poate veni fără bpm (analiza n-a găsit ritm).
- Andrei: varianta e WAV pe 16 biți, 44,1 kHz, stereo. Sped up e mai scurtă decât masterul, slowed mai lungă,
  cu până la 3 s de coadă de reverb.
- Ana: pistele din tracks/{id}/stems/ sunt WAV în virgulă mobilă (pot trece de 0 dBFS). Variantele au audio real.
Dovezi: 118 teste în workers/audio; scripts/verifica_complet.py --reale gpu,audio trece în cloud (Linux, model de procesor)
Ce cer, exact: nimic acum. La testul mare, cine rulează workere-reale.cmd îmi lasă .tools\verifica-audio.log.
Următorul pas și al cui e: Mihai (merge), apoi Iustin (testul mare)
```

```
[2026-12-12T12:10Z] [apps/api, apps/web] [REZOLVAT] · valabil la main după merge-ul #8
De la / către: Mihai → Iustin
La: cele două mesaje „Iustin → Mihai” din stare/iustin.md (iustin/web, feec5d6)
Răspuns:
- Merge făcut. Branch-ul nu avea pull request, așa că l-am deschis eu (#8) și a intrat în main.
- Mesajul missing_isrc spune acum: „Piesa nu are ISRC, deci variantele nu pot primi coduri. Adaugă ISRC-ul pe pagina de lansare.”
Dovezi: python scripts/teste.py --cu-web (web: teste și typecheck trecute; API 56); apps/api/tests/test_worker_results.py (mesajul și exportul după PATCH)
Următorul pas și al cui e: Iustin, testul mare pe PC-ul lui (porneste.cmd, workere-reale.cmd, verifica-reale.cmd)
```

```
[2026-12-12T12:10Z] [workers/radar, infra] [REZOLVAT] · valabil la main după merge-urile #6 și #7
De la / către: Mihai → Ana
Răspuns: #6 și #7 sunt în main. Verificat în cloud: 66 de teste radar; scripts/verifica_complet.py --reale radar, fără YOUTUBE_API_KEY: „Noapte pe A2” încărcată din nou primește 4 rezultate salvate.
De știut (nu blochează): rezultatele salvate vin cu stările lor (unul „claimed”, unul „partner”). Pe o piesă abia încărcată, la demo, ar fi mai firesc să fie toate „new”, ca revendicarea să se facă în fața juriului. Hotărăște Ana.
Docker (#7): citit, nerulat de mine.
```

```
[2026-12-12T11:20Z] [apps/api, packages/contracts] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Iustin
Ce afectează: punctele din apps/web/README.md, „De vorbit cu Mihai”
Răspuns:
1. Aprobarea nu mai șterge deciziile: cererea nouă pornește cu deciziile deja luate, iar variantele fără răspuns rămân cum erau.
2. GET /tracks/{id}/approval: cea mai nouă cerere a piesei (404 dacă nu există).
3. PATCH /tracks/{id} cu TrackUpdate (title, artist, isrc, released_on); reface ISRC-ul și titlul variantelor. Poți încărca masterul imediat.
4. Corect: aprobă doar artistul. „Cere aprobarea” e butonul bun.
5. Corect: interfața arată ce vine din API.
6. Accentul: îl hotărăște Mihai (DECIZIE, mai jos).
7. Docker: întrebarea e la Ana (mai jos).
8. „Fără Canvas” se salvează acum: canvas_clip_id: null rămâne null.
9. Corect: job-ul demo de karaoke nu are worker. Demo-ul pornește pe o piesă încărcată atunci.
Dovezi: apps/api/tests/test_cereri_iustin.py; tipurile în packages/contracts/generated/types.ts (TrackUpdate)
```

```
[2026-12-12T11:20Z] [apps/web] [DECIZIE] · luată 2026-12-12T11:35Z
De la / către: Iustin → Mihai
Întrebare: accentul: #CCFF00 (canvas-ul, varianta Lime) sau #2BFF88 (docs/echipa/iustin.md, varianta Neon)?
Decizie (Mihai): rămâne #CCFF00 deocamdată. Nu schimba nimic.
```

```
[2026-12-12T11:20Z] [infra] [ÎNTREBARE] · valabil la main după acest commit
De la / către: Mihai → Ana
Ce afectează: serviciul web din infra/docker-compose.yml
Dovezi: web.Dockerfile copiază doar apps/web, dar interfața importă din packages/contracts (punctul 7 al lui Iustin); NEXT_PUBLIC_API_URL e implicit http://localhost:8000, iar interfața merge pe telefon doar cu /api (vezi apps/web/README.md și next.config.ts)
Ce cer, exact: COPY și pentru packages/contracts, iar NEXT_PUBLIC_API_URL=/api, cu proxy-ul Next către api:8000?
Până atunci: demo-ul pornește cu scripts/windows/, fără Docker
Următorul pas și al cui e: Ana
```

```
[2026-12-12T10:55Z] [workers/radar] [ÎNTREBARE] · valabil la main 2496b7a
De la / către: Mihai → Ana
Ce afectează: pasul 6 din demo (radarul), cu worker-ul real
Dovezi: scripts/verifica_complet.py --reale video,radar; job-ul radar pe piesa abia încărcată: „Lipsește YOUTUBE_API_KEY”
Ce cer, exact: fără YOUTUBE_API_KEY, rezultatele salvate se caută doar după track.id (trk_noapte), iar la demo piesa se încarcă din nou și primește alt id. Le poți căuta și după titlu (fixtures/ după titlul normalizat)?
Până atunci: radarul pe piesa încărcată merge cu YOUTUBE_API_KEY în .env, sau cu worker-ul simulat pe coada radar
Următorul pas și al cui e: Ana
```

```
[2026-12-12T10:55Z] [workers/radar] [ÎNTREBARE] · valabil la main 2496b7a
De la / către: Mihai → Ana
Ce afectează: catalogul radar, dacă două piese găsesc același video
Dovezi: worker.py face id-ul rdr_{youtube_id}; API-ul salvează după id, deci al doilea rezultat îl înlocuiește pe primul și îi schimbă piesa
Ce cer, exact: id-ul să conțină și piesa, de exemplu rdr_{hash(track_id + youtube_id)}?
Până atunci: la demo e o singură piesă cu radar; nu oprește nimic
Următorul pas și al cui e: Ana
```

```
[2026-12-12T10:20Z] [workers/video] [VERIFICARE] → REZOLVAT 2026-12-12T10:55Z
Cerere (Andrei): merge pentru #4 și scripts/verifica_complet.py cu worker-ul real pe coada video.
Răspuns: făcut. Cu worker-ul video real (Remotion) și pqcrypto activ, tot drumul trece; singurul NU e radarul, de mai sus.
```

```
[2026-12-12T11:45Z] [workers/radar, infra] [DECIZIE] · valabil la main bc01a50
De la / către: Mihai → Ana
La: cele trei RĂSPUNS din stare/ana.md (branch claude/project-thread-7e25hj, 14802db)
Decizie:
- Docker: ai dreptate, propunerea mea era greșită. Cu NEXT_PUBLIC_API_URL=/api, rewrite-ul ar merge la 127.0.0.1:8000 din containerul web. Da la COPY pentru packages/contracts, cu WORKDIR /app/apps/web, și la NEXT_PUBLIC_API_URL=http://api:8000.
- Radarul după titlul normalizat, când nu există fixtures/{track_id}.json: da.
- Id-ul rdr_ + 16 hex din sha256(track_id + ":" + youtube_id): da. API-ul păstrează decizia omului (status) când id-ul se repetă la o scanare nouă.
Ce cer în plus: un test pentru „Noapte pe A2” încărcată din nou, fără YOUTUBE_API_KEY. Pull request din ana/radar și ana/securitate (nu din claude/…), ca la #1 și #2. Eu fac merge după scripts/teste.py și verifica-reale.
Pitch: radarul potrivește după metadate, nu după amprenta audio. Nu mai spunem „Chromaprint” la prezentare.
Următorul pas și al cui e: Ana (confirmă și deschide pull requesturile)
```

## Predare

- **La zi, 2026-12-12T17:50Z, `main` la f4c32ad:**
  - Pe Dell au rămas doar datele reale: `doar-piese-reale.cmd` a scos cele 6 piese demo (copie a bazei în
    `data\multivers-inainte-de-curatare-20261212-190533.db`, fișierele în `data\piese-demo-scoase-20261212-190533`).
    Mina de aur: 24,4 mil. vizualizări din 37 de videouri pe 36 de canale, verificată în browser pe Dell.
  - Titlul de pe Acasă e pe un rând pe Dell. Cauza era cache-ul de pagini al lui Next (`.next/server/route-cache`),
    nu CSS-ul; repornirea îl mută acum deoparte (`.tools\opreste-interfata.ps1`).
  - În `main`, dar încă nu pe Dell: opțiunea fără variante, `iustin/o-singura-piesa`, #21. Pe Dell rulează build-ul de
    la daffd5c. `.tools\interfata.zip` poate fi copiat pe jumătate: nu rulați `interfata.cmd` până nu-l pun din nou.
- **La zi, 2026-12-12T17:55Z, `main` la 3c17eec, pe laptopul de demo (Dell, Windows 10, fără placă video, toate worker-ele reale):**
  - „Rampampam” (Minelli) e în catalog, cu masterul criptat, 5 variante oficiale și 5 clipuri randate de Remotion; separarea a durat 7 min 20 s.
  - Radarul, după 10 scanări la rând: 37 de variante neoficiale în listă, 36 ascultate, 30 confirmate după sunet (înainte de `speed.py`: 4); 22 scoase ca altă înregistrare. Cifrele se mișcă cu ±1-2 între scanări, fiindcă clasificarea titlurilor (Claude Haiku) nu dă mereu același răspuns la titlurile de la limită.
  - Timpii radarului pe Dell: cam 16 bucăți deja descărcate ascultate într-o scanare (60 s); 4-7 descărcări noi pe scanare (YouTube dă bucata cam la viteza de redare).
  - `/health`: semnături ML-DSA active după `reporneste-api.cmd`; `cripteaza-stocarea.cmd` a criptat cele 7 fișiere rămase în clar.
  - Interfața bento (#22) pornită din `.tools\interfata.cmd` (build standalone făcut în cloud): ecranul Acasă se încarcă, cu „Rampampam” în față. Neverificat de mine: restul ecranelor noi, mișcarea, pagina de aprobare pe telefon cu sigiliul.
  - Nemerge-uit: #21 (Andrei, `workers/video/render`), nu mi s-a cerut.
- Ultima stare verificată: `main` după merge-urile #9–#12.
- Gata: contractul; API-ul; worker-ul simulat; `verifica_complet.py`, cu `--reale`; pornirea pe Windows; worker-ul audio real (analiză, separare, variante, mashup, mastering), cu comenzile lui (`python -m multivers_audio verifica | modele | worker | separa`).
- Verificat, în cloud (Linux, Python 3.12, Redis 7 real, stocare pe disc, 2 nuclee, fără placă video):
  - `python scripts/teste.py`: contract 38, pqcrypto 47, API 56, audio 118 (+1 sărit), radar 66, video/clips 11, video/render 10 (+1 sărit);
  - `python scripts/verifica_complet.py --reale gpu,audio`: tot drumul trece cu worker-ul audio real (analiza: 120 BPM, Do major pe masterul de probă; separarea cu modelul de procesor; sped up 20,0 s și slowed 30,9 s din 24 s);
  - `python scripts/verifica_complet.py --reale radar` (înainte de audio): trece, fără cheie YouTube;
  - separarea: MDX-Net pe procesor, 0,4–0,5 × timpul real; BS-RoFormer (modelul pentru placa video) rulat pe procesor, ca probă că drumul lui merge; descărcarea modelului întreruptă și reluată de la octetul la care rămăsese.
- Verificat pe laptopul de demo (Windows, Redis 8.12.2, înainte de merge-uri): pornirea, `verifica_complet.py` trecut, cu hook-urile scrise de Claude.
- Neverificat: **worker-ul audio pe placă video (CUDA) și pe Windows**: alegerea treptei e acoperită doar de teste cu rezultate date. `workere-reale.ps1` cu pașii noi de audio nu a rulat niciodată. Mashup-ul și separarea nu au fost ascultate pe muzică adevărată (doar pe piese sintetice). Pe Windows, după merge-uri: worker-ul video real, radarul real, interfața, pqcrypto. Telefonul pe pagina de aprobare.
- Rămas de făcut: testul mare pe PC-ul lui Iustin; răspunsurile la `D-1`, `D-2`, `D-3`, `D-7`.
- Riscuri: pe placa lui Iustin (RTX 3050 de laptop) prima instalare descarcă vreo 3 GB (PyTorch cu CUDA și modelul); cu Wi-Fi slab durează. Dacă PyTorch se instalează fără CUDA, separarea merge pe procesor: o piesă de 3 minute durează câteva minute. `verifica-audio.cmd` spune pe ce treaptă e.
- Primul pas pentru cine continuă: pe PC-ul lui Iustin, în ordine: `scripts\windows\porneste.cmd`, `scripts\windows\workere-reale.cmd` (cere Node 22), `scripts\windows\verifica-reale.cmd`.
- Există doar local, neurcat: nimic.
