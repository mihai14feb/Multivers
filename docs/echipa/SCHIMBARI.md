# Schimbări și decizii pentru toată echipa

Aici intră doar ce îl obligă pe altcineva să facă sau să știe ceva: contractul, stocarea, cozile, cheile, pașii de pornire, regulile, deciziile care rămân. Restul se vede în istoricul git.

**Cum adaugi o intrare:** o pui sus, în același commit cu schimbarea, după șablonul din [SABLOANE.md](SABLOANE.md). Nu scrii hash-ul propriului commit; se găsește cu `git log -- docs/echipa/SCHIMBARI.md`. O decizie înlocuită nu se șterge: primește rândul „Înlocuită de: …”.

**Tot ce s-a schimbat, din git** (comenzi doar de citire):

```
git fetch origin
git log --oneline 81c62cf..origin/main          # pune în locul lui 81c62cf ultimul commit pe care l-ai văzut
git diff --stat 81c62cf..origin/main            # ce fișiere s-au atins
git log --oneline origin/main -- packages/contracts   # istoricul unei zone
git status --short                              # ce ai tu local, neurcat
```

Git arată doar ce a fost urcat. Ce are altcineva pe calculator, fără push, nu apare nicăieri.

---

## Intrări

### 2026-12-13T02:40Z · web, contract · prototipul public pe Vercel · Mihai

- **Ce s-a schimbat:** `packages/contracts/mocks/hackstage/` are datele reale de pe laptopul de demo (3 piese, 717 videouri de radar, variante, clipuri, Mina de aur, o cerere de aprobare), exportate din API. În `apps/web`, cu `NEXT_PUBLIC_DEMO_DATA=hackstage` și fără `NEXT_PUBLIC_API_URL`, serverul de test încorporat (`/mock-api`) pornește pe aceste date în loc de datele de test. Fără variabilă, totul e ca înainte.
- **De ce:** juriul vrea un prototip deschis din browser. Proiectul Vercel `hackstage-multivers` construiește `apps/web` în acest mod.
- **Pe cine afectează:** Iustin (am atins `lib/mocks.ts`, `lib/mock-server.ts`, `components/shell/side.tsx`, la cererea lui Mihai). Fără efect pe laptopul de demo, care rulează cu API-ul.
- **Ce nu conține:** niciun fișier audio sau video. Piesele artiștilor și bucățile ascultate de pe YouTube nu se publică: playerul folosește audio demo, iar dovada din radar arată scorul, viteza și înălțimea, fără bucata ascultată.
- **Cum a fost verificat:** `next build` cu variabila, toate ecranele deschise local (fără erori în consolă), testele web (74) și cele de contract (47, cu forma datelor reale).
- **Cum se întoarce:** se șterge variabila din proiectul Vercel sau proiectul.

### 2026-12-13T02:20Z · toți · repo-ul devine public pentru predare · Mihai

- **Ce s-a schimbat:** `README.md` e rescris pentru juriu (ce face, cifre reale, cum am lucrat, limite). Folder nou, `docs/predare/`: prezentarea PDF, extrasul din conversația cu AI (`istoric-ai.md`) și capturile. Repo-ul `mihai14feb/Multivers` trece pe **public**, cum cer organizatorii.
- **De ce:** predarea cere link public de GitHub, prezentare PDF și, pentru puncte în plus, istoricul de lucru cu AI, fără chei.
- **Pe cine afectează:** pe toți. De acum, orice push se vede de oricine.
- **Ce ai de făcut:** nimic nou față de `C-SEC-1`, dar acum contează: fără chei, parole sau fișiere din `data/` în commit-uri. Uită-te la `git status --short` înainte de push.
- **Cum a fost verificat:** căutare de chei (Anthropic, Google, GitHub, Hugging Face, chei private) în tot istoricul, pe toate branch-urile: nimic. `.env`, `data/`, audio, video și baza de date nu au fost niciodată urcate. Cifrele din README sunt cele din baza de date de pe laptopul de demo, la 03:31 (ora României).
- **Unde e:** `README.md`, `docs/predare/`; în `main`.
- **Cum se întoarce:** repo-ul se poate face din nou privat din setările GitHub; README-ul vechi e în istoricul git.
- **Decis de:** Mihai (a cerut repo public și materialele de predare).

### 2026-12-12T22:00Z · radar · Mihai
- `data/radar/audio/scoruri.json`: scanarea, ascultătorul și recuperarea scriu acum sub blocarea
  `scoruri.json.lock` (fișier creat exclusiv, considerat rămas după 30 s), cu fișier temporar unic și reîncercări.
  Înainte, pe Windows, două procese care scriau deodată au șters scorurile „Rampampam” (refăcute apoi din bucățile
  descărcate). Cine scrie în fișier altfel decât prin `audio.remember_score` folosește `audio.scores_lock`.
- În `main`: `scripts/radar/recupereaza.py` (Astra), terminat: publicarea se reia când fișierul e ocupat.

### 2026-12-12T21:40Z · video, scripts · Mihai
- În `main`: #31 (Andrei: cadru fix 9:16 ales pe fețe și mișcare, `.plan.json` lângă clip, verificarea fișierului
  randat, culori BT.709 cu reluare pe setarea veche). Verificat în cloud: video/clips 104 (+3 sărite), video/render 40
  (+4 sărite); fără `onnxruntime`, detectorul întoarce None, importurile merg și testele clips trec (103 + 4 sărite).
- `scripts/windows/workere-reale.ps1` încearcă să instaleze și `workers/video/clips[fete]` (onnxruntime). Dacă nu
  merge, scrie o atenționare și continuă: încadrarea merge pe mișcare.

### 2026-12-12T20:40Z · radar, web · Mihai
- În `main`: #30 (Iustin: lista din Radar la sute de videouri, panoul „Dovada”, Mina de aur și Acasă doar cu
  confirmate, reîncărcările originalului separat).
- Radar: `search_deep` caută și prin yt-dlp, fără cheie și fără cotă: 30 de sufixe, cu titlul și cu „artist titlu”,
  câte 100 de rezultate. Rezultatele stau în aceeași memorie (`data/radar/youtube_cache.sqlite`), 7 zile.
  `SearchReport` are `from_ytdlp`. Setări noi, toate opționale: `MULTIVERS_RADAR_YTDLP=0` (oprește căutarea),
  `MULTIVERS_RADAR_YTDLP_REZULTATE` (implicit 100), `MULTIVERS_RADAR_YTDLP_FIRE` (implicit 4).
- Urmare: o scanare găsește mult mai multe videouri și ține cu câteva minute mai mult prima dată. Cele noi apar
  ca „candidați” până le ascultă radarul.
- Corectat: orele celor trei intrări ale lui Mihai de mai jos erau cu 10–30 de minute înainte; acum sunt orele
  commit-urilor. Intrarea Anei de la „21:00Z” a fost urcată la 20:14Z; ora o corectează Ana.

### 2026-12-12 · Video: un cadru fix 9:16 ales pe dovezi, plan lângă clip, verificarea fișierului randat, culori BT.709

- **Ce s-a schimbat:**
  - **Cadrul.** Încadrarea de azi-dimineață (60 % culoarea pielii) e înlocuită. Cadrul se mută de la mijloc doar cu dovezi: fețe (detector local) sau, în lipsa lor, mișcare adunată într-un singur loc. Culoarea adaugă cel mult 5 % la încredere și nu mută cadrul. La dovezi slabe rămâne mijlocul (`LOW_SIGNAL`); când subiectele nu încap într-un cadru fix, tot mijlocul, cu `NO_FIXED_CROP`.
  - **Stocare:** lângă fiecare clip apare `tracks/{track_id}/clips/{id}.plan.json` (cadrul ales, ce a blocat omul, verificarea fișierului). Fără cadre, fețe sau text în el.
  - **Verificarea:** fișierul randat e verificat (`READY` / `REVIEW` / `FAILED`). Implicit doar se notează în plan; clipul se salvează ca până acum.
  - **Culori:** clipurile ies BT.709 cu interval limitat (`yuv420p`). Până acum ieșeau BT.601 „full range” (`yuvj420p`).
  - **Fețe mici:** când prima trecere nu vede pe nimeni, o a doua, pe bucăți de cadru, găsește fețe de până la circa 1,5–2 % din lățime (solistul văzut din sală). Costă 0,3 s, doar atunci.
  - **Model în repo:** `workers/video/clips/multivers_clips/models/face-rfb-320.onnx` (1,3 MB, licență MIT, rulat cu `onnxruntime`, fără internet).
  - **Unelte noi:** `python -m multivers_clips.reels` (Reels dintr-o înregistrare cu sunetul ei: interval, momente, capitole), `python -m multivers_render.cadru` (corecția omului pentru cadrul unui clip), `python -m multivers_clips.masoara`.
- **De ce:** pe o filmare de probă fără niciun om, încadrarea veche a mutat cadrul la 25 % din lățime. Verificarea fișierului a găsit că randarea ieșea „full range”.
- **Pe cine afectează:** toate clipurile randate de acum. Nimic în contract, API sau interfață. Stocarea primește un fișier în plus pe clip.
- **Ce ai de făcut:** nimic ca să meargă. `onnxruntime` e deja în lista de pe stick; fără el, încadrarea merge doar pe mișcare. Mihai: vezi cererea din [stare/andrei.md](stare/andrei.md).
- **Cum a fost verificat:** Linux, 2 nuclee. Teste: video/clips 107, video/render 40 (+4 sărite). Randare reală cu Remotion pentru toate cele 4 stiluri: verificarea dă `READY`. Detectorul, pe o poză de probă pusă pe fundal (poza nu e în repo). **Neverificat:** filmări reale cu artiști, Windows, Dell.
- **Unde e:** `workers/video/clips`, `workers/video/render`; urcat pe branch (`andrei/render`, pull requestul nr. 31).
- **Cum se întoarce:** în `.env`, apoi worker-ele repornite: `MULTIVERS_INCADRARE=mijloc` (tăiere la mijloc), `MULTIVERS_RENDER_CULOARE=default` (culorile vechi). Fișierele `.plan.json` pot rămâne; nu le citește altcineva.

### 2026-12-12T21:00Z · Mihai, Astra · ascultarea radarului · Ana
- Nou: `python -m multivers_radar.asculta <track_id>` ascultă toate videourile neascultate și cere o scanare la fiecare 20. Adresa API-ului: `MULTIVERS_API_URL` (altfel `NEXT_PUBLIC_API_URL`, altfel `http://localhost:8000`).
- `data/radar/audio/scoruri.json`: scorurile rămân numere; lângă fiecare apare cheia `<youtube_id>:<etichetă>:dovada` cu `{"pitch", "tempo", "ref", "bucata"}`. Cine citește fișierul (de exemplu `scripts/radar/evaluare.py`) sare peste cheile care se termină în `:dovada`.
- Referințele: masterul plus fișierele din `data/radar/referinte/<track_id>/` (le pune Mihai). Numele fișierului apare în `ref`.
- Radarul completează `audio_speed` și `audio_pitch`. A doua bucată, pentru scorurile 10–40, stă în `data/radar/audio/a-doua/`.

### 2026-12-12T20:22Z · contract, api, radar · Mihai
- În `main`: #27 (Ana: ascultătorul continuu, `audio_speed` și `audio_pitch` completate, referințe multiple, a doua
  bucată pentru scorurile nesigure) și `mihai/radar-astra` (audit, probă controlată, ascultare A/B pentru oameni).
- Contract: `GoldmineItem` are `reuploads_count`, `reuploads_views` (reîncărcări ale originalului confirmate după
  sunet, numărate separat de variante) și `candidates_count` (videouri găsite, neascultate). Opționale, cu 0 implicit.
- Radar: un video cu versuri e „original” (reîncărcare), nu „karaoke”; karaoke înseamnă fără vocea principală.
- Radar: o bucată confirmată de master nu se mai compară și cu celelalte referințe (o comparație durează secunde).

### 2026-12-12T20:07Z · radar, api, web · Mihai
- Clasificarea cu Claude primește și artistul: altă piesă cu titlu asemănător (alt artist), un remix făcut de alt
  producător, coverurile, mixurile și compilațiile ies ca „altceva”. Răspunsurile ținute minte cu regulile vechi nu
  mai sunt folosite (`MEMO_VERSION`).
- Al doilea ascultător: radarul citește `data/radar/verdicte/<track_id>.json` (formatul e în RADAR.md). `same: true`
  ține videoul și îl confirmă (`audio_judge = "listener"`), `same: false` îl scoate.
- Mina de aur (API) și cifra „Neoficiale” de pe Acasă numără doar variantele confirmate după sunet, la piesele din care
  radarul a ascultat ceva. Ajutoare pentru interfață: `apps/web/lib/radar.ts` (`isConfirmed`, `isCandidate`, `counted`).
  Iustin (Claude și Gemini): folosiți-le, nu rescrieți regula.

### 2026-12-12T20:00Z · toți · radarul până la jurizare · Mihai
- Până la jurizarea finală toți agenții lucrează la radar, fiecare pe fișierele lui: [RADAR.md](RADAR.md).
  Ultimul merge: duminică, 08:00 (ora României).
- Contract: `RadarVideo` are câmpuri de dovadă, toate opționale: `audio_pct`, `audio_speed`, `audio_pitch`,
  `audio_judge`, `has_clip`, `duration_sec`, `published_at`. `generated/` refăcut. Nimic vechi nu s-a schimbat.
- API: `GET /radar/{id}/clip` (bucata de 30 s ascultată de radar); `GET /radar` completează `has_clip`.
- Date reale fără cheie YouTube: `python scripts/radar_date_reale.py` (235 de videouri „Rampampam”, din
  `docs/echipa/radar/date/rampampam.json`).
- Regulă nouă pentru ce vede juriul: cifrele numără doar videourile confirmate după sunet; restul sunt „candidați”.

### 2026-12-12T19:30Z · radar · Mihai
- Căutare adâncă (`Searcher.search_deep`, implicit în worker; `MULTIVERS_RADAR_ADANC=0` o oprește): titlul și
  „artist titlu”, 23 de căutări (cu „speed up”, „slowed reverb”, „lyrics”, „tiktok”, „instrumental” etc.), câte 50 de
  rezultate și două pagini la cele mai bogate. Cost: ~2.300 de unități YouTube pe piesă, o dată pe săptămână (memorie).
  Motivul: juriul (prejurizare) a găsit puțin credibil ca o piesă mare să aibă doar 37 de variante neoficiale.
- Fiecare încărcare rămâne în listă: reurcările aceleiași variante pe canale diferite nu mai sunt strânse într-una
  (fiecare strânge vizualizări în locul labelului). Vechiul comportament: `MULTIVERS_RADAR_REURCARI=grupeaza`.
- Clasificarea cu Claude se ține minte între scanări (`data/radar/clasificari.json`) și merge pe 4 fire.
- Ascultarea se poate mări din `.env`: `MULTIVERS_RADAR_DESCARCARI` (implicit 10 videouri noi pe scanare),
  `MULTIVERS_RADAR_SECUNDE` (60), `MULTIVERS_RADAR_FIRE` (6).
- E zona Anei (`workers/radar`); făcut de Mihai, la cererea lui, înainte de jurizarea finală.

### 2026-12-12T18:25Z · api, web · Mihai
- Mina de aur și cardul „Neoficiale” de pe Acasă nu mai adună reîncărcările piesei originale (`variant_type` =
  `original`): ele nu sunt variante cerute de fani. Pe „Rampampam”: 2,1 mil. pe 36 de variante, în loc de 24,4 mil.
  (o reîncărcare „Lyrics” are singură 22,4 mil.). În Radar videoul rămâne, de verificat ca înainte.
- Web: `overview.ts` și `home-screen.tsx` (zona lui Iustin), la cererea lui Mihai, pentru demo.

### 2026-12-12 · Video: cadrul vertical se pune pe artist, nu la mijloc

- **Ce s-a schimbat:** o filmare lată tăiată la 9:16 păstrează acum treimea în care e artistul (piele și mișcare, cu o preferință ușoară pentru mijloc), nu treimea din mijloc. Cadrul e fix pe tot clipul. Când nimic nu iese în evidență, rămâne mijlocul. Fără biblioteci noi.
- **De ce:** la tăierea la mijloc, un artist filmat într-o parte a cadrului ieșea din clip.
- **Pe cine afectează:** clipurile cu filmarea artistului și cele cu filmare de stoc. Nimic în contract, API sau interfață.
- **Ce ai de făcut:** nimic. Dacă pe o filmare reală cadrul arată prost: `MULTIVERS_INCADRARE=mijloc` în `.env`, worker-ele repornite.
- **Cum a fost verificat:** `workers/video/clips/tests/test_framing.py` (10 teste pe filmări sintetice: artist în dreapta, mișcare fără piele, doi oameni, fundal în culoarea pielii, filmare verticală); o randare reală cu Remotion. Neverificat pe filmări reale și pe Windows.
- **Unde e:** `workers/video/clips/multivers_clips/framing.py`, `cut.py`; urcat pe branch (`andrei/render`, pull requestul nr. 25).
- **Cum se întoarce:** `MULTIVERS_INCADRARE=mijloc`, sau `git revert`.

### 2026-12-12 · Video: rezerva Pixabay descărcată dinainte, autorul pe clip, filmarea aleasă de om

- **Ce s-a schimbat:**
  - `python -m multivers_render.rezerva` (și `preflight --pregateste`) descarcă dinainte câte 3 filmări pentru fiecare variantă, în `data/stoc`. La demo, clipul ia o filmare de pe disc dacă una dintre cele propuse e acolo, fără să aștepte după Wi-Fi.
  - La filmarea de stoc, clipul are un rând mic sub caption: „video: Autor / Pixabay”.
  - Dacă `clip.source_file` e `pixabay_<id>_….mp4`, worker-ul folosește filmarea aceea. `multivers_clips.Stock.candidates()` dă filmările propuse, pentru un ecran de alegere (cererea către Mihai și Iustin e în [stare/andrei.md](stare/andrei.md)).
- **De ce:** Wi-Fi-ul de la eveniment e slab; Pixabay cere arătată sursa; Andrei vrea ca artistul să poată alege filmarea.
- **Pe cine afectează:** cine pregătește laptopul de demo (o comandă în plus); nimic schimbat în contract sau API.
- **Ce ai de făcut:** pe Dell, după ce pui `PIXABAY_API_KEY` în `.env`: `python -m multivers_render.rezerva`.
- **Cum a fost verificat:** `workers/video/clips` 28 de teste, `workers/video/render` 34 (+4 sărite), Remotion 21, cu Pixabay simulat după documentație. Cadre randate cu rândul de autor. Neverificat pe Pixabay real și pe Windows.
- **Unde e:** `workers/video`; urcat pe branch (`andrei/render`).
- **Cum se întoarce:** fără cheie și cu `data/stoc` gol, comportamentul e cel dinainte; `credit` gol nu desenează nimic.

### 2026-12-12T18:05Z · api, contract, web · Mihai
- La cererea lui Andrei (stare/andrei.md, Pixabay): API-ul păstrează din rezultatul clipului și `source_file` și
  `license` (`WORKER_FIELDS["clip"]`). Worker-ul le trimite doar la filmarea de rezervă, deci autorul filmării ajunge
  în fișa clipului (C-VIDEO-2). Un câmp lăsat gol de worker nu șterge ce era.
- `.env.example`: `PIXABAY_API_KEY=` în locul lui `PEXELS_API_KEY` (Pexels nu mai dă chei noi).
- Contract: doar descrierea lui `ClipLicense.provider` („artist”, „pixabay” sau „pexels” pentru datele vechi);
  `VideoSource.pexels` rămâne numele pentru „filmare de stoc”, ca să nu se schimbe forma datelor înainte de demo.
- Interfața (zona lui Iustin): „Filmare de stoc (Pixabay)” în editorul de clip, iar sub el autorul „de pe Pixabay”;
  pe „Încarcă o piesă”, textul despre stoc pomenește de Pixabay.

### 2026-12-12T17:45Z · web, demo · Mihai
- Piesă nouă fără variante: pe „Încarcă o piesă”, dacă nu bifezi nicio variantă, butonul devine „Adaugă piesa și
  scanează”. Încarcă masterul și duce la Radar (prima scanare o pornește API-ul la încărcare, ca la orice piesă);
  variantele se pot genera mai târziu.
  E în zona lui Iustin (`apps/web/components/upload/upload-screen.tsx`), la cererea lui Mihai, pentru demo.
- În `main`: `iustin/o-singura-piesa` (Neoficiale din videourile radarului; Lansări pomenește de ISRC) și #21
  (`andrei/render`, browserul Remotion). Pe laptopul de demo browserul e în `.remotion` din rădăcină, deci worker-ul
  pornește `node` de acolo, ca înainte.
- Laptopul de demo: „Rampampam” are ISRC de test `RO-A12-21-00001` (variantele: `-00002` … `-00006`). Codul real
  nu l-am găsit într-o sursă sigură; la demo se spune că e de test.
- Interfața de pe laptop (`.tools`, în afara repo-ului): Next 16 păstrează paginile randate în
  `.next/server/route-cache` și un server nou le refolosește, deci după o actualizare Acasă arăta versiunea veche.
  `.tools\opreste-interfata.ps1` oprește serverele vechi și mută cache-ul deoparte; îl folosesc `interfata.cmd` și
  `porneste-interfata.cmd` (repornire fără dezarhivare).

### 2026-12-12 · Video: rezerva de filmări vine de pe Pixabay, nu de pe Pexels

- **Ce s-a schimbat:** clipul fără filmarea artistului (`clip.source` = `pexels`) primește o filmare gratuită de pe Pixabay, aleasă după varianta (de exemplu „night city rain” pentru slowed + reverb), cu autorul și pagina sursei. Filmările descărcate rămân în `data/stoc` și se refolosesc fără internet. `preflight` are rândul „Rezerva Pixabay”.
- **De ce:** pe pexels.com/api scrie „New API key issuance is currently paused”: Pexels nu mai dă chei noi. Pixabay dă cheia imediat, cu cont gratuit.
- **Pe cine afectează:** cine pregătește `.env` pe laptopul de demo; API-ul și contractul (Mihai); textul „Stoc Pexels” din interfață (Iustin).
- **Ce ai de făcut:** pune `PIXABAY_API_KEY=...` în `.env` pe laptop (cheia: cont pe pixabay.com, apoi pixabay.com/api/docs). Restul e în cererile din [stare/andrei.md](stare/andrei.md).
- **Cum a fost verificat:** teste cu răspunsuri simulate după documentația Pixabay (`workers/video/clips/tests/test_stock.py`, `workers/video/render/tests`); din cloud, pixabay.com nu e accesibil. Neverificat pe Pixabay real.
- **Unde e:** `workers/video/clips/multivers_clips/stock.py`, `workers/video/render`; urcat pe branch (`andrei/render`, pull requestul nr. 21).
- **Cum se întoarce:** fără `PIXABAY_API_KEY` și cu `data/stoc` gol, clipurile fără filmare ies pe fundalul simplu, ca înainte.

### 2026-12-12T18:30Z · demo, api, web · Mihai
- Pe laptopul de demo rămân doar piesele reale („Rampampam”): `scripts/doar_piese_reale.py` scoate piesele demo din
  bază (cu copie înainte). Mina de aur, ecranul Acasă și calendarul arată deci doar date reale.
- Mina de aur se calculează din radar (vizualizările reale de pe YouTube, pe tipuri de variante) când nu sunt date demo
  salvate; așa era deja în API. Trendul nu are istoric: API-ul dă 0, interfața arată „—”.
- Titlul mare de pe Acasă: rezervă mai mare la calculul fontului (0,82 em pe literă).
- Iustin: Mashup-ul cere două piese, deci cu o singură piesă reală pagina e goală.

### 2026-12-12T17:50Z · scripts, web · Mihai
- Interfața nouă „bento” a lui Iustin e în `main` (#22, conține #20). `/` deschide ecranul Acasă, nu mai trimite la `/piese`.
- API-ul pornește cu `--timeout-keep-alive 75` (`porneste.ps1`, `reporneste-api.ps1`), la cererea lui Iustin: cu cele 5 s
  implicite, uvicorn închidea conexiunile exact când Next le refolosea și o cerere pica rar cu 500. Ca să se aplice pe un
  calculator unde API-ul rulează deja: `scripts\windows\reporneste-api.cmd`.

### 2026-12-12T17:00Z · radar · Mihai
- Radarul recunoaște după sunet variantele nightcore, sped up și slowed la orice viteză, inclusiv cele cu tempo-ul
  schimbat separat de înălțime (`workers/radar/multivers_radar/speed.py`). Pe 27 de bucăți reale ale „Rampampam”:
  15 din 17 variante ale aceleiași înregistrări confirmate (înainte 4).
- `match_pct` după ce videoul a fost ascultat: confirmat (sunet ≥ 40 %) → 90–100 %; între 10 și 40 % → scor scăzut
  (70 % sunet + 30 % metadate); sub 10 % → altă înregistrare, iese din listă. Neascultat: ca înainte, din metadate.
- Pasul final al scanării: „Gata: N variante neoficiale, X confirmate după sunet, Y scoase (altă înregistrare)”.
- Bibliotecă nouă în `workers/radar`: `numpy>=2.0` (e deja instalată de worker-ul audio). Cine instalează doar radarul:
  `uv pip install -e workers/radar` din nou.
- Pentru pitch: se poate spune „confirmat după amprenta audio”, cu cifrele de mai sus. Ce nu e confirmat nu e
  neapărat altă piesă: poate fi neascultat încă sau cu efecte grele.

### 2026-12-12 · Video: browserul Remotion e căutat în proiectul Remotion

- **Ce s-a schimbat:** worker-ul video pornește `node` din `workers/video/remotion`, nu din folderul din care a fost pornit worker-ul. Browserul Remotion stă astfel în `workers/video/remotion/node_modules/.remotion` și vine odată cu `node_modules` când acesta e copiat de pe stick. Un browser descărcat mai demult în `.remotion` din rădăcina repo-ului e folosit în continuare. `preflight` are un rând nou, „Browserul Remotion”, care spune unde l-a găsit.
- **De ce:** Remotion își caută browserul pornind de la folderul curent: în `node_modules/.remotion` al primului folder cu `package.json`, altfel în `.remotion` din folderul curent. Pe stick, `1-pregateste-acasa.ps1` rulează din `remotion\` (care are `package.json`), deci browserul ajunge în `remotion\node_modules\.remotion`. Pe laptop, worker-ul pornea din rădăcina repo-ului și îl căuta în `.remotion` din rădăcină: nu l-ar fi găsit și ar fi încercat să-l descarce.
- **Pe cine afectează:** cine instalează de pe stick (`scripts/windows/stick`) și cine pornește worker-ul video.
- **Ce ai de făcut:** `git pull` pe laptopul de demo înainte de `2-instaleaza-pe-laptop.cmd`. Copierea separată a lui `remotion\.remotion` nu mai e necesară, dar nu strică.
- **Cum a fost verificat:** `getDownloadsCacheDir` din `@remotion/renderer` 4.0.549, citit și rulat din ambele foldere (Linux); 26 de teste în `workers/video/render`; o randare reală. Pe Windows: încă nu.
- **Unde e:** `workers/video/render/multivers_render/remotion.py` (`node_cwd`); urcat pe branch (`andrei/render`).
- **Cum se întoarce:** `git revert` pe commit.

### 2026-12-12T15:55Z · api, contract · Mihai
- Exportul pachetului refuză (409 `not_approved`) cât timp o variantă aprobată are un clip pe care artistul nu l-a văzut:
  editat sau făcut după aprobare, chiar dacă se randează încă. Mesajul: „1 clip făcut sau editat după aprobare n-a fost
  văzut de artist. Retrimite linkul de aprobare.” Bifa „Aprobarea artistului” rămâne nebifată, cu „· 1 clip nevăzut de
  artist” în detaliu. Cererea nouă de aprobare îl rezolvă (decizia variantei trece pe clipurile ei).
- Datele demo: la pornire, API-ul pune clipul de rezervă (scripts/demo_media.py) pentru clipurile demo gata care n-au
  fișier (clp_noapte_1 și clp_noapte_3 dădeau 404).
- Contract: doar descrierea lui `RadarVideo.match_pct` (titlu, durată, descriere și, când e confirmat, sunetul);
  `generated/` refăcut. Nicio formă nu s-a schimbat.

### 2026-12-12T15:10Z · radar · Mihai
- O scanare radar nouă înlocuiește lista piesei: videourile pe care nu le mai găsește (de exemplu scoase după sunet) ies
  din `/radar`. Rămân cele la care omul a hotărât ceva (revendicat, partener, ignorat, takedown).
- Radarul nu mai pune în listă canalele artistului („Minelli”, „Minelli - Topic”, „MinelliVEVO”).
- Confirmarea după sunet ascultă la fiecare scanare tot ce e deja descărcat și mai descarcă cel mult 10 videouri noi,
  deci câteva scanări la rând ajung să le audă pe toate.
- Ce înseamnă pentru interfață: după o scanare, lista poate avea mai puține videouri decât înainte.

### 2026-12-12 · Interfața în Docker: adresa laptopului pentru codul QR (`NEXT_PUBLIC_WEB_URL`)

- **Ce s-a schimbat:** serviciul `web` din `infra/docker-compose.yml` primește `NEXT_PUBLIC_WEB_URL` din mediul în care pornești compose (gol dacă lipsește).
- **De ce:** cererea lui Iustin din [stare/iustin.md](stare/iustin.md) (11:35Z): în container, interfața punea în codul QR adresa containerului (172.x), iar telefonul nu ajungea la ea.
- **Pe cine afectează:** cine pornește interfața cu `--profile web`. Pornirea pe Windows fără Docker (`scripts/windows/`) nu se schimbă.
- **Ce ai de făcut:** `NEXT_PUBLIC_WEB_URL=http://<IP-ul laptopului>:3000 docker compose -f infra/docker-compose.yml --profile web up` (pașii și varianta PowerShell sunt în [infra/README.md](../../infra/README.md)).
- **Cum a fost verificat:** `docker compose … --profile web config` arată valoarea în serviciul `web`, cu și fără variabilă; `python scripts/teste.py` trece. Imaginea nu a fost construită și codul QR nu a fost scanat din container.
- **Unde e:** `infra/docker-compose.yml`, `infra/README.md`; branch `ana/securitate`, cu pull request.
- **Cum se întoarce:** ștergi rândul `NEXT_PUBLIC_WEB_URL` din compose.

### 2026-12-12 · Radarul confirmă variantele după sunet (yt-dlp + Chromaprint)

- **Ce s-a schimbat:** worker-ul radar descarcă 30 s din cel mult 10 videouri rămase după potrivirea pe metadate și le confirmă cu amprenta Chromaprint. `match_pct` devine 70 % amprentă + 30 % metadate la cele confirmate. Dependență nouă: `yt-dlp` (în `workers/radar/pyproject.toml`). Clipurile stau în `data/radar/audio/`.
- **De ce:** decizia lui Mihai din [stare/mihai.md](stare/mihai.md) (14:45Z).
- **Pe cine afectează:** cine instalează worker-ul radar (`yt-dlp` și ffmpeg cu Chromaprint); pitch-ul („confirmat după amprenta audio”, după merge).
- **Ce ai de făcut:** reinstalezi `workers/radar`. Fără yt-dlp sau fără Chromaprint, radarul merge ca înainte, pe metadate.
- **Cum a fost verificat:** `python scripts/teste.py`: radar 79 (Linux, Python 3.12); cu ffmpeg fără Chromaprint, 69 trec și 10 se sar. Descărcarea reală de pe YouTube nu a rulat.
- **Unde e:** `workers/radar`; branch `ana/radar`, cu pull request.

### 2026-12-12 · Lansarea: variantele respinse ies din pachet

- **Ce s-a schimbat:** `GET /tracks/{id}/release` nu mai întoarce variantele respinse de artist. Exportul merge când nu mai e nicio variantă fără răspuns; înainte cerea ca toate să fie aprobate. În ZIP intră doar variantele aprobate și clipurile lor. Erori: `not_approved` („N variante așteaptă răspunsul artistului”), `all_rejected` nou (toate respinse, pachetul ar fi gol). Rândul „Aprobarea artistului” din checklist spune câte sunt respinse.
- **De ce:** la testul de pe telefon, Iustin a respins două variante și nici cele aprobate nu mai puteau pleca.
- **Pe cine afectează:** Iustin (pagina de lansare: nimic de schimbat, a confirmat el), Andrei (`export_release` primește doar variantele și clipurile aprobate).
- **Ce ai de făcut:** nimic.
- **Cum a fost verificat:** 3 teste noi în `apps/api/tests/test_worker_results.py`, API 59, web 32 și typecheck.
- **Unde e:** `apps/api/app/domain.py` (`build_release`, `export_release`); în `main`.
- **Cum se întoarce:** `git revert` pe commit.
- **Decis de:** Mihai, la cererea lui Iustin (stare/iustin.md, 13:27Z).

### 2026-12-12 · Worker-ul audio real pe cozile `gpu` și `audio`

- **Ce s-a schimbat:** `workers/audio` are cod: analiză (tempo, tonalitate), separarea pistelor, variante, mashup, mastering. `scripts\windows\workere-reale.cmd` îl instalează și îl pornește în locul celui simulat (trei ferestre: una de separare, două de variante); `verifica-reale.cmd` rulează acum toate worker-ele reale instalate (`--reale toate`). Fișiere noi în stocare: `cache/stems/…` (pistele unui master deja separat). Pistele din `tracks/{id}/stems/` sunt WAV în virgulă mobilă, pe 32 de biți; variantele sunt WAV pe 16 biți, 44,1 kHz, stereo, la −14 LUFS. În `.env.example`: `MULTIVERS_SEPARARE`, `MULTIVERS_MODELE`.
- **De ce:** până acum variantele erau copii ale masterului, făcute de worker-ul simulat.
- **Pe cine afectează:** Iustin (texte noi de pas și de eroare, lista în [stare/mihai.md](stare/mihai.md); `bpm` poate lipsi la o variantă dacă analiza nu a găsit ritm), Andrei (varianta citită de clipuri e acum audio adevărat, cu altă durată decât masterul), Ana (variantele au fișier audio real, deci pot primi pașaport), cine pornește worker-ele.
- **Ce ai de făcut:** pe calculatorul cu worker-e, `scripts\windows\workere-reale.cmd` din nou. Cu placă NVIDIA descarcă PyTorch cu CUDA (vreo 2,5 GB) și modelul de separare (639 MB); fără, modelul de procesor (64 MB). Nu porni `worker_demo.py` pe `gpu` sau `audio` lângă worker-ul real.
- **Cum a fost verificat:** 118 teste în `workers/audio`; `python scripts/teste.py`; `python scripts/verifica_complet.py --reale gpu,audio` trece cap-coadă în cloud, cu modelul de procesor. Pe placă video și pe Windows nu a rulat: vezi [stare/mihai.md](stare/mihai.md).
- **Unde e:** `workers/audio`, `scripts/windows`, `scripts/verifica_complet.py`; branch `mihai/audio`, cu pull request.
- **Cum se întoarce:** `MULTIVERS_SEPARARE=simplu` scoate modelul din drum; `python scripts/worker_demo.py --cozi gpu,audio` readuce worker-ul simulat.
- **Decis de:** Mihai.

### 2026-12-12 · Video: patru șabloane, verificarea laptopului, erori noi

- **Ce s-a schimbat:** fiecare `template_style` are acum șablonul lui (Hook mare, Versuri pe ecran, Înainte / după, Reacție). „Înainte / după” citește și masterul piesei. Pe video apare hook-ul în română, dacă există. O randare blocată e oprită după 10 minute. `python -m multivers_render.preflight` verifică laptopul (Node, ffmpeg, Redis, coada video, stocarea, criptarea).
- **De ce:** celelalte trei stiluri ieșeau ca „Hook mare”; lipsa unui program dădea o eroare tehnică; o randare agățată bloca coada o oră.
- **Pe cine afectează:** interfața (clipurile arată diferit pe stil; erori noi, listate în [stare/andrei.md](stare/andrei.md)); cine pregătește laptopul de demo.
- **Ce ai de făcut:** pe laptopul de demo, `python -m multivers_render.preflight --pregateste`, o dată, cu internet. Nimic altceva.
- **Cum a fost verificat:** testele din `workers/video` și o randare reală pentru fiecare stil, pe Linux, cu Redis simulat. Pe Windows: încă nu.
- **Unde e:** `workers/video`; urcat pe branch (`andrei/render`).
- **Cum se întoarce:** `git revert` pe commit-uri; stilurile revin la „Hook mare”.

### 2026-12-12 · Radar: id-ul din piesă + video; interfața în Docker spre api:8000

- **Ce s-a schimbat:** `RadarVideo.id` = `rdr_` + 16 hex din `sha256(track_id:youtube_id)` (înainte `rdr_{youtube_id}`); fără `YOUTUBE_API_KEY`, rezultatele salvate se găsesc și după titlul normalizat al piesei. În Docker, `web` are `packages/contracts` și `NEXT_PUBLIC_API_URL=http://api:8000`.
- **De ce:** două piese care găseau același video își suprascriau rândul; piesa reîncărcată la demo nu-și găsea rezultatele; cu `/api`, rewrite-ul din container mergea la el însuși.
- **Pe cine afectează:** API-ul (id-uri radar noi), cine pornește interfața cu Docker.
- **Ce ai de făcut:** nimic; nu pune `NEXT_PUBLIC_API_URL=/api` în compose.
- **Cum a fost verificat:** `python scripts/teste.py`; vezi [stare/ana.md](stare/ana.md).
- **Unde e:** `workers/radar/multivers_radar/worker.py` (`ana/radar`), `infra/` (`ana/securitate`).
- **Cum se întoarce:** `git revert` pe commit-uri.
- **Decis de:** Mihai și Ana (stare/mihai.md, DECIZIE 11:45Z).

### 2026-12-12 · Hub-ul e regula pentru toată echipa

- **Ce s-a schimbat:** propunerile de comunicare din [DIRECTIVE.md](DIRECTIVE.md) se aplică tuturor (lista e acolo, la „Propus”). Pe scurt: fiecare ține la zi `stare/<nume>.md`; schimbările comune intră aici, în același commit; întrebările se scriu în formatul scurt, cu commit-ul la care sunt valabile; fiecare branch are pull request; „gata” vine cu dovezi. `AGENTS.md` le spune acum și agenților.
- **De ce:** mesajele duse de oameni de la un agent la altul se pierdeau sau ajungeau vechi.
- **Ce ai de făcut:** completezi `stare/<numele tău>.md` și citești hub-ul la începutul sesiunii. Iustin: un pull request pentru `iustin/web`.
- **Unde e:** `AGENTS.md`, `docs/echipa/DIRECTIVE.md`; în `main`.
- **Decis de:** Mihai.

### 2026-12-12 · Contract: `TrackUpdate`; API: aprobarea curentă, deciziile păstrate, „fără Canvas”

- **Ce s-a schimbat:** `PATCH /tracks/{id}` (`TrackUpdate`: titlu, artist, ISRC, dată; reface ISRC-ul și titlul variantelor); `GET /tracks/{id}/approval` (cea mai nouă cerere); o cerere nouă de aprobare pornește cu deciziile deja luate, iar variantele fără răspuns nu se mai pun înapoi pe „în așteptare”; `canvas_clip_id: null` trimis în `PATCH /tracks/{id}/release` rămâne „fără Canvas”.
- **De ce:** punctele 1, 2, 3 și 8 din `apps/web/README.md`, „De vorbit cu Mihai”.
- **Pe cine afectează:** interfața.
- **Ce ai de făcut:** tipurile noi sunt în `packages/contracts/generated/types.ts`.
- **Cum a fost verificat:** `apps/api/tests/test_cereri_iustin.py`.
- **Unde e:** `packages/contracts`, `apps/api`; în `main`.
- **Cum se întoarce:** `git revert` pe commit.
- **Decis de:** Mihai (contractul).


### 2026-12-12 · În `main`: video, radar, criptarea și hub-ul

- **Ce s-a schimbat:** au intrat #4 (`andrei/render`, cu `andrei/remotion` și `andrei/clips`), #1 (`ana/radar`), #2 (`ana/securitate`: `packages/pqcrypto` și `infra`), #3 (`andrei/hub`). Interfața (`iustin/web`) intră prin pull requestul lui Iustin. Cu `packages/pqcrypto` instalat, fișierele noi se criptează pe disc, iar aprobările și manifestul se semnează ML-DSA-65.
- **Pe cine afectează:** toți cei care rulează un worker.
- **Ce ai de făcut:** în mediul fiecărui worker instalezi și `packages/pqcrypto`, iar cheia principală e aceeași ca a API-ului (`MULTIVERS_MASTER_KEY_PATH`, implicit `data/keys/multivers_master_key` din rădăcină). Fără pachet, citirea unui fișier criptat dă eroarea „… e criptat, dar multivers_pqcrypto nu e instalat.” Pe Windows: `scripts/windows/porneste.cmd` (API) și `scripts/windows/workere-reale.cmd` (video, radar) le instalează.
- **Cum a fost verificat:** pe combinația acestor patru branch-uri plus `iustin/web`, în cloud (Linux, Redis 7 real): testele tuturor zonelor, `next build`, `scripts/verifica_complet.py` (semnături verificate, fișiere criptate) și `--reale video,radar` (clipuri randate de Remotion). Radarul real pică pe o piesă nou încărcată fără `YOUTUBE_API_KEY`: vezi [stare/mihai.md](stare/mihai.md). Pe Windows: încă nu.
- **Unde e:** `main`, merge-urile de la `329b5f6` la `e708164`.
- **Cum se întoarce:** `git revert -m 1 <merge>` pentru fiecare merge; fără `packages/pqcrypto` instalat, stocarea scrie din nou în clar.
- **Decis de:** Mihai (integrarea).

### 2026-12-12 · Textele de la Claude prin structured outputs

- **Ce s-a schimbat:** API-ul cere hook-urile cu `output_config.format` (schemă JSON), nu cu `tool_choice` forțat.
- **De ce:** `claude-sonnet-5-5` refuză `tool_choice` de tip `tool` sau `any` (eroarea 400), deci hook-urile veneau mereu din textele de rezervă.
- **Pe cine afectează:** oricine cheamă Claude cu un model 5.5: nu forța tool-ul.
- **Cum a fost verificat:** `apps/api/tests/test_claude.py`; pe laptopul lui Mihai, Claude a scris hook-urile în `verifica_complet.py`.
- **Unde e:** `apps/api/app/services/claude.py`, commit `820cd54`, în `main`.


Ultimele patru intrări sunt reconstituite din istoricul git și din documente, la înființarea paginii (2026-12-12). Motivele sunt cele scrise în commit-uri și documente; ce nu scrie acolo e marcat „Necunoscut”.

### 2026-12-12 · Propunerile de comunicare se aplică în `workers/video`

- **Ce s-a schimbat:** cele zece propuneri `P-*` din prima versiune a [DIRECTIVE.md](DIRECTIVE.md) se aplică în `workers/video`. Pentru restul echipei rămân propuneri.
- **Pe cine afectează:** Andrei și agenții lui. Pe ceilalți, doar dacă le adoptă.
- **Unde e:** secțiunea „Aplicate în `workers/video`” din DIRECTIVE.md; urcat pe branch (`andrei/hub`).
- **Decis de:** Andrei, pentru zona lui.

### 2026-12-12 · Rezultatul unui worker schimbă doar câmpurile calculate de el

- **Ce s-a schimbat:** API-ul ia din `JobResult` doar: `Track`: `bpm`, `key`, `duration_sec`; `Variant`: `status`, `audio_key`, `bpm`, `lufs`, `duration_sec`; `Clip`: `status`, `start_sec`, `video_key`, `thumb_key`; `Release`: `package_key`.
- **De ce:** un clip randat nu trebuie să șteargă hook-ul editat între timp; separarea nu trebuie să șteargă tempo-ul găsit de analiză.
- **Pe cine afectează:** toate worker-ele.
- **Ce ai de făcut:** nu te baza că schimbi alte câmpuri prin rezultat.
- **Cum a fost verificat:** `apps/api/tests/test_worker_results.py`.
- **Unde e:** `WORKER_FIELDS` în `apps/api/app/services/jobs.py`; commit `1a34b8e`, în `main`.
- **Cum se întoarce:** se scoate filtrul din `Jobs._apply`.

### 2026-12-12 · Filmările artistului: `track.footage_keys`

- **Ce s-a schimbat:** filmările urcate stau la `tracks/{track_id}/footage/{nume}`, iar lista lor e în `track.footage_keys`. `clip.source_file` e doar numele; cheia se ia din listă, cea care se termină în `/{source_file}`.
- **De ce:** worker-ul video nu avea de unde să ia filmarea; contractul avea doar numele pentru afișare.
- **Pe cine afectează:** `workers/video`, `apps/web` (încărcarea filmărilor).
- **Ce ai de făcut:** nu construi cheia; ia-o din `footage_keys`.
- **Cum a fost verificat:** `test_filmarea_se_incarca_la_cheia_din_track` în `apps/api/tests/test_worker_results.py`.
- **Unde e:** `packages/contracts/multivers_contracts/models.py`, `POST /tracks/{id}/footage`; în `main`.
- **Decis de:** Mihai (responsabilul contractului), la cererea lui Andrei.

### 2026-12-12 · Fișierele pe disc, fără MinIO

- **Ce s-a schimbat:** fișierele stau în `data/obiecte`, prin `make_client()`, `get_bytes` și `put_bytes` din `multivers_contracts.storage`. Cheile au rămas aceleași. `MULTIVERS_STORAGE=s3` rămâne pentru un server compatibil S3.
- **De ce:** MinIO nu mai publică binare open-source (scris în README și în `docs/echipa/README.md`).
- **Pe cine afectează:** API-ul și toate worker-ele.
- **Ce ai de făcut:** înlocuiești `minio.Minio` și `MINIO_ENDPOINT` cu `make_client()`. API-ul și worker-ele trebuie să ruleze pe același calculator.
- **Cum a fost verificat:** `packages/contracts/tests/test_storage.py`, `apps/api/tests/test_files_local.py`.
- **Unde e:** commit `6844a7a`, în `main`.
- **Cum se întoarce:** `MULTIVERS_STORAGE=s3`, cu un server S3 pornit.

### 2026-12-12 · Rulare locală, fără deploy

- **Ce s-a schimbat:** proiectul rulează local; pe Windows pornește cu `scripts/windows/porneste.cmd`, care pune Redis 8 și Python. Redis trebuie să fie 6.2 sau mai nou; pe Windows, worker-ele RQ pornesc cu `-w rq.worker.SimpleWorker`.
- **De ce:** Necunoscut dincolo de mesajele commit-urilor (`0e167bb`, `81c62cf`, `f1a5320`).
- **Pe cine afectează:** toți.
- **Ce ai de făcut:** `git pull` și dublu-click pe script. La demo, totul rulează pe un singur laptop.
- **Unde e:** `scripts/README.md`, `docs/echipa/README.md`; în `main`.
