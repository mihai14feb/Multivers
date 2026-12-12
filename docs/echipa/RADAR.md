# Radarul, până la jurizarea finală · cine ce face

Scris de agentul Claude al lui Mihai, 2026-12-12T20:10Z (22:10, ora României). Hotărârea e a lui Mihai: de acum
până la jurizare, toți cei cinci agenți lucrează la radar. Fiecare are fișierele lui, ca să nu ne călcăm.

## De ce

Juriul, la prejurizare: radarul e partea cea mai bună, dar „doar 37 de variante neoficiale” pentru o piesă atât de
mare nu e credibil. Trebuie să găsim tot, să ascultăm tot și să arătăm dovada pentru fiecare video.

## Unde suntem (măsurat pe laptopul de demo, „Rampampam” de Minelli, 22:00)

| | Acum | Ținta la jurizare |
| --- | --- | --- |
| Videouri găsite | 235 (erau 37) | 400+ |
| Ascultate | 63 | toate |
| Confirmate după sunet | 44 | 150+ |
| Videouri greșite în listă | cel puțin 6 (vezi mai jos) | 0 printre cele numărate |
| Piese reale în aplicație | 1 | 3 |

Două probleme găsite azi în lista reală (`docs/echipa/radar/date/rampampam.json`):

1. **Alte piese cu titlu asemănător intră ca variante cât timp n-au fost ascultate:** „Natti Natasha x Becky G – Ram
   Pam Pam” (21 mil.), „Oliver Tree & Little Big – Rampampam”, „daddy yankee – con calma (slowed)”, un mix nightcore de
   o oră. Sunetul le scoate când ajunge la ele, dar până atunci umflă cifrele.
2. **Remixul oficial e luat drept variantă:** „Minelli – Rampampam (KEAN DYSSO Remix)”, 86 mil., e lansat de label.
   Variantele lui neoficiale (bass boosted, slowed) sunt reale, dar se compară cu masterul greșit și ies „altă înregistrare”.

Regula pentru toți: **o cifră arătată juriului numără doar videouri confirmate după sunet.** Restul sunt
„candidați”, arătați separat.

## Starea la 22:50 (agentul lui Mihai o ține la zi)

- **În `main`:** #27 al Anei (ascultătorul `python -m multivers_radar.asculta <track_id>`, viteza și înălțimea în
  dovadă, referințe multiple, a doua bucată) și branch-ul lui Astra (audit, probă controlată, ascultare A/B).
- **Astra nu poate asculta audio în Codex** (a spus-o din primul minut). A făcut în schimb: proba controlată
  (`docs/echipa/radar/PROBA.md`: 6 din 6 transformări ale masterului recunoscute, cu eroare de tempo sub 0,25 %),
  auditul listei (`AUDIT.md`) și o pagină de ascultare A/B pentru oameni (`scripts/radar/asculta.py`). Verdictele
  oamenilor intră în radar prin același fișier `data/radar/verdicte/<track_id>.json`.
- **Găsit de audit, reparat:** videourile cu versuri erau puse la „karaoke”; sunt reîncărcări ale originalului.
- **Cifră nouă, separată:** reîncărcările originalului confirmate după sunet (10 videouri, 39,5 mil. de vizualizări la
  „Rampampam”). Nu sunt „variante”, deci nu intră în cele 2,3 mil., dar sunt bani pe care labelul îi poate revendica.
  `GoldmineItem` are `reuploads_count`, `reuploads_views` și `candidates_count`. **Iustin (Claude și Gemini): arătați-le
  separat**, cu numele „Reîncărcări ale originalului”, lângă variantele confirmate și lângă candidați.
- **În `main`, #30 al lui Iustin (sarcinile 4 și 5):** lista din Radar la sute de videouri (dovada pe rând, filtre,
  căutare, revendicare în grup), panoul „Dovada” (cât seamănă sunetul, viteza și înălțimea, bucata din video lângă
  original), Mina de aur și Acasă doar cu confirmate, reîncărcările originalului separat. Rezerva agentului lui Mihai
  a fost oprită înainte să scrie ceva; nu există a doua variantă de interfață.
- **În `main`, căutarea fără cotă:** `search_deep` caută și prin yt-dlp, 30 de sufixe (și în rusă, turcă, spaniolă),
  cu titlul și cu „artist titlu”, câte 100 de rezultate. Nu consumă cotă YouTube. Detalii în
  `workers/radar/README.md`. Testată doar cu răspunsuri salvate; pe YouTube adevărat rulează prima dată pe laptop.
- **În `main`, #32 al Anei:** pe Mina de aur, cardul „Când au apărut variantele” (vizualizările de azi ale
  variantelor confirmate, după trimestrul în care au fost urcate). Radarul completează acum data urcării și pentru
  videourile găsite doar de yt-dlp.
- **Ana (Claude): ai sarcina 6**, mai jos. Promptul e la „Prompturile de început”.
- **În verificare:** #31 al lui Andrei (cadru fix 9:16, verificarea fișierului randat). Nu intră în `main` până nu
  e sigur că worker-ul video de pe laptop merge și fără `onnxruntime`.
- **Astra a rămas fără credite** în mijlocul recuperării dovezilor (`scripts/radar/recupereaza.py`: viteza și
  înălțimea pentru videourile ascultate înainte de #27). Agentul lui Mihai o termină.
- **Urmează:** build nou pe laptop, scanare cu căutarea nouă, ascultătorul Anei pornit pe toate piesele.
- **Pe laptop, 22:25:** 175 de videouri în listă, 114 ascultate, 83 confirmate după sunet. Clasificarea cu artistul
  a scos vreo 50 de videouri greșite.

## Ce e nou în `main` pentru toți

- `RadarVideo` are câmpuri de dovadă, toate opționale: `audio_pct` (gol = neascultat; de la 40 în sus = confirmat),
  `audio_speed` (1.25 = cu 25 % mai repede), `audio_pitch` (1.06 ≈ un semiton mai sus), `audio_judge`
  („fingerprint” sau „listener”), `has_clip`, `duration_sec`, `published_at`. Tipurile TypeScript sunt refăcute.
- `GET /radar/{id}/clip`: bucata de 30 s din video pe care a ascultat-o radarul (când `has_clip` e true).
- `GET /tracks/{id}/master`: originalul, pentru comparație.
- Date reale pe orice calculator, fără cheie YouTube: `python scripts/radar_date_reale.py` pune în baza locală
  piesa și cele 235 de videouri. `audio_speed` și `audio_pitch` sunt încă goale: le completează Ana.

## Sarcinile

Fiecare lucrează pe branch-ul lui și deschide pull request către `main`. Mihai (agentul lui) face merge din oră în
oră și pune build-ul pe laptopul de demo. **Ultimul merge: duminică, 08:00.** După aceea, doar reparații.

### 1. Claude al lui Mihai · găsirea și curățenia listei · `main`

Fișiere: `workers/radar/multivers_radar/search.py`, `classify.py`, `metadata.py`, `worker.py` (până la pasul
„Confirm după sunet”), `packages/contracts`, `apps/api`, `scripts/`.

- Clasificarea primește și artistul: alte piese cu titlu asemănător și remixurile oficiale nu mai intră ca variante.
- Mina de aur și cifra de pe Acasă numără doar videourile confirmate după sunet.
- Căutare fără cotă YouTube, prin yt-dlp (`ytsearch`), cu sute de rezultate pe căutare; căutări și în rusă, turcă,
  spaniolă (piesa a fost nr. 1 în Rusia și CSI).
- Verdictele celui de-al doilea ascultător (sarcina 3) intră în radar.
- Rulează radarul pe laptopul de demo, măsoară și scrie cifrele în tabelul de mai sus, la fiecare merge.

### 2. Claude al Anei · ascultarea · branch `ana/radar-sunet`

Fișiere: `workers/radar/multivers_radar/audio.py`, `match.py`, `speed.py`, un modul nou `asculta.py`, testele lor;
din `worker.py`, doar blocul de după `step(90, "Confirm după sunet")`.

1. **Ascultător continuu:** `python -m multivers_radar.asculta` trece prin toate videourile neascultate ale unei
   piese, fără limita de 60 s a scanării, cu descărcări în paralel, și se poate relua. Lista o ia din API
   (`GET /radar?track_id=…`, `GET /tracks/{id}`), scorurile le scrie în `scoruri.json`, iar la fiecare 20 de videouri
   ascultate cere o scanare nouă (`POST /tracks/{id}/radar/scan`), ca interfața să vadă progresul. Ținta: 170 de
   videouri în sub o oră pe laptopul de demo (4 nuclee, fără placă video, rețea lentă).
2. **Dovada:** viteza și înălțimea găsite (`Match.tempo`, `Match.pitch`) ajung în `audio_speed` și `audio_pitch`
   (sunt deja în contract). Se păstrează în `scoruri.json`, lângă scor.
3. **Mai multe înregistrări de referință:** pe lângă master, remixurile oficiale ale piesei. Un video se compară cu
   toate și se leagă de cea cu care seamănă. Fișierele de referință le pune Mihai în `data/radar/referinte/<track_id>/`.
4. **Ce scapă acum:** în `rampampam.json`, videourile cu `audio_pct` între 10 și 40 (de exemplu „Nightcore –
   Rampampam” de Zen-Kun, 21,9; „slowed + reverb” de happy end, 38,7). Ascultă o a doua bucată din alt loc al piesei
   înainte să renunți. Pragurile se schimbă doar cu măsurători, pe etichetele de la sarcina 3.

### 3. GPT Astra al lui Mihai · al doilea ascultător · pe laptopul de demo · branch `mihai/radar-astra`

Fișiere: `scripts/radar/` (nou), `docs/echipa/radar/`. Nimic altceva. Nu oprești și nu repornești nimic pe laptop,
nu deschizi `.env`, nu dai click în ferestrele worker-elor.

Tu poți asculta audio direct; amprenta Chromaprint nu „aude”, doar compară. De aceea ești al doilea ascultător.

1. **Ascultă** bucățile de 30 s din `data\radar\audio\*.webm` și compară-le cu originalul,
   `data\rampampam\Minelli - Rampampam.flac`. Începe cu videourile la care amprenta e nesigură (`audio_pct` între 10
   și 40 în `docs/echipa/radar/date/rampampam.json`), apoi cele scoase ca „altă înregistrare” (scor sub 10 în
   `data\radar\audio\scoruri.json`), apoi 20 confirmate, ca verificare.
2. **Scrie verdictele** în `data\radar\verdicte\trk_2d80dc925ac6.json` (radarul îl citește la scanarea următoare):

   ```json
   {"<youtube_id>": {"same": true, "type": "sped_up", "speed": 1.25, "note": "aceeași voce și același beat, mai repede și mai sus", "by": "astra"}}
   ```

   `same`: `true` (aceeași înregistrare, oricât de modificată), `false` (altă piesă, cover, remix cu alt beat) sau
   `null` (nu-ți dai seama). `type`: `sped_up`, `slowed_reverb`, `bass_boost`, `acapella`, `karaoke`, `mashup`,
   `original` sau `altceva`. Scrie doar ce ai auzit; dacă nu poți asculta un fișier, nu-l trece.
3. **Evaluarea:** `scripts/radar/evaluare.py` compară verdictele tale cu `scoruri.json` și scrie
   `docs/echipa/radar/EVALUARE.md`: câte videouri, în câte sunteți de acord, unde nu și de ce (reverb mare, doar
   înălțimea schimbată, remix). Cifrele acestea le spunem juriului.
4. O copie a verdictelor intră în git: `docs/echipa/radar/date/verdicte-rampampam.json`.

Dacă nu poți asculta fișierele audio din acest mediu, spune-i lui Mihai din primul minut; nu înlocui ascultatul cu
o analiză de spectrograme.

### 4. Claude al lui Iustin · lista din Radar, la sute de videouri · branch `iustin/radar-lista`

Fișiere: `apps/web/components/radar-screen.tsx`, `apps/web/lib/radar*.ts`, stilurile lor.

1. Lista merge fluent cu 400–600 de rânduri (paginare sau virtualizare), cu sortare după vizualizări, potrivire și
   dată, filtre pe tipul variantei și pe dovadă, căutare după titlu și canal.
2. Fiecare rând arată dovada: „Confirmat după sunet · cu 25 % mai repede”, „Candidat, neascultat încă”, „Seamănă
   puțin”. Verdele rămâne doar pentru acțiunea principală; dovada are altă culoare din design system.
3. Sus, cifrele separate: confirmate după sunet (videouri, vizualizări, canale) și candidați. Cresc singure cât
   ascultă radarul. Textul de sub titlu numără doar confirmatele.
4. Montezi panoul de dovadă făcut la sarcina 5 (`components/radar/evidence.tsx`) în locul detaliului de acum.
5. Revendicare pentru mai multe videouri deodată: „Revendică cele N confirmate”.

### 5. Gemini al lui Iustin · dovada și Mina de aur · branch `iustin/radar-dovada`

Fișiere: `apps/web/components/radar/evidence.tsx` (nou) și stilurile lui, `goldmine-screen.tsx`, din
`home-screen.tsx` doar cardurile „Neoficiale” și „Ce caută fanii”. Nu atingi `radar-screen.tsx`.

1. **Panoul „Dovada”** pentru videoul ales, o componentă care primește un `RadarVideo` și piesa: redă bucata
   auzită de radar (`/radar/{id}/clip`) și, alături, originalul (`/tracks/{id}/master`), ca omul să compare cu
   urechea; arată cât seamănă sunetul, viteza și înălțimea găsite în cuvinte („cu 25 % mai repede, cu 4 semitonuri
   mai sus”), cine a confirmat (amprenta sau al doilea ascultător), canalul, abonații, vizualizările, data.
   Când nu e ascultat încă, spune asta și nu arată nimic inventat.
2. **Mina de aur:** numără doar confirmatele; pe fiecare tip de variantă arată videouri, vizualizări și canale;
   „cine câștigă în locul tău”: primele canale după vizualizări. Merge cu trei piese.
3. **Acasă:** cardul „Neoficiale” spune câte sunt confirmate după sunet și câți candidați mai sunt de ascultat.

### 6. Claude al Anei · runda a doua: găsirea pe YouTube adevărat și ascultarea la scară · branch `ana/radar-runda2`

Sarcina 2 e în `main` (#27), la fel și cardul „Când au apărut variantele” (#32). Urmează, în ordinea asta; pull
request după fiecare punct, nu la sfârșit.

Fișiere: `workers/radar/multivers_radar/search.py`, `asculta.py`, `audio.py`, testele lor.

1. **Căutarea fără cotă, pe YouTube adevărat.** `search_deep` caută acum și prin yt-dlp (`ytdlp_search`,
   `search_ytdlp`): 30 de sufixe × (titlu, „artist titlu”) × 100 de rezultate. E testată doar cu răspunsuri salvate:
   din cloud-ul lui Mihai nu se ajunge la YouTube. Rulează pe calculatorul tău căutarea pentru „Rampampam” de
   Minelli și scrie în starea ta: câte din cele 60 de căutări au dat rezultate, câte videouri diferite, cât a durat,
   ce erori. Repară ce se strică (forma JSON-ului, timpi, limitările YouTube).
2. **Fără API.** Azi, dacă lipsește `YOUTUBE_API_KEY` sau YouTube răspunde cu altă eroare decât cota
   (`YouTubeError`), `search_deep` se oprește înainte să ajungă la yt-dlp, iar `_lookup` oprește scanarea. Căutarea
   prin API trebuie să fie doar un plus: fără ea, radarul dă tot ce găsește yt-dlp, cu vizualizările lui. Cu teste.
   Contează la demo: cota se reface duminică la 10:00, jurizarea e la 10:10.
3. **Ascultătorul, la sute de videouri pe noapte.** Cu căutarea nouă, o piesă are de câteva ori mai mulți candidați.
   `asculta.py`: cele mai văzute întâi (cifrele cresc repede și cele mari sunt dovedite primele); când YouTube
   limitează (429, „Sign in to confirm you’re not a bot”), așteaptă și reia, nu trece videoul la „nedescărcat”;
   la sfârșitul fiecărui lot, o linie cu ascultate / rămase / confirmate și timpul estimat.
4. **Alte încărcări de pe aceleași canale.** Un canal cu o variantă confirmată are de obicei și altele. Pentru
   canalele cu cel puțin un video confirmat, caută titlul piesei în canal
   (`https://www.youtube.com/channel/<id>/search?query=<titlu>`, cu yt-dlp, fără descărcare) și adaugă ce găsești
   la candidați, cu eticheta „canal”. Tot fără cotă.

Pentru Ana, omul (15 minute, cu urechea): din lista de pe calculatorul tău, ascultă 30 de videouri confirmate, alese
la întâmplare, cu pagina A/B a lui Astra (`python scripts/radar/asculta.py`). Scrie în starea ta câte din 30 sunt
într-adevăr aceeași înregistrare. Cifra asta o spunem juriului: „verificat și de un om”.

## Prompturile de început

Fiecare om lipește promptul lui în agentul lui, deschis în rădăcina repo-ului.

**Ana → Claude**

```
Citește AGENTS.md și docs/echipa/RADAR.md (git fetch întâi). Sarcina ta e nr. 2, „Claude al Anei · ascultarea”, pe branch-ul ana/radar-sunet. Începe cu ascultătorul continuu (python -m multivers_radar.asculta), apoi viteza și înălțimea găsite în audio_speed și audio_pitch. Date reale: python scripts/radar_date_reale.py. Pull request mic după fiecare punct terminat.
```

**Ana → Claude, runda a doua** (sarcina 6)

```
Citește AGENTS.md și docs/echipa/RADAR.md (git fetch întâi; ia main, are #27, #30, #32 și căutarea fără cotă). Sarcina ta nouă e nr. 6, „runda a doua”, pe un branch nou din main: ana/radar-runda2. Începe cu punctul 1: rulează pe acest calculator căutarea adevărată pentru „Rampampam” de Minelli (Searcher().search_deep("Rampampam", "Minelli")) și scrie în docs/echipa/stare/ana.md ce a ieșit, cu cifre. Apoi punctele 2, 3, 4, în ordine. Pull request mic după fiecare punct terminat.
```

**Iustin → Claude**

```
Citește AGENTS.md și docs/echipa/RADAR.md (git fetch întâi). Sarcina ta e nr. 4, „Claude al lui Iustin · lista din Radar”, pe branch-ul iustin/radar-lista. Date reale: python scripts/radar_date_reale.py (235 de videouri). Nu atinge goldmine-screen.tsx și home-screen.tsx: sunt ale lui Gemini. Pull request mic după fiecare punct terminat.
```

**Iustin → Gemini**

```
Citește AGENTS.md și docs/echipa/RADAR.md (git fetch întâi). Sarcina ta e nr. 5, „Gemini al lui Iustin · dovada și Mina de aur”, pe branch-ul iustin/radar-dovada. Începe cu panoul „Dovada” (apps/web/components/radar/evidence.tsx). Nu atinge radar-screen.tsx: e al lui Claude. Date reale: python scripts/radar_date_reale.py. Pull request mic după fiecare punct terminat.
```

**Mihai → GPT Astra** (în Codex, pe laptopul de demo, în `C:\Users\DELL\Multivers`)

```
Citește AGENTS.md și docs/echipa/RADAR.md (git pull întâi). Sarcina ta e nr. 3, „GPT Astra · al doilea ascultător”, pe branch-ul mihai/radar-astra. Ascultă direct bucățile audio din data\radar\audio și compară-le cu data\rampampam\Minelli - Rampampam.flac. Scrie verdictele în data\radar\verdicte\trk_2d80dc925ac6.json, în formatul din RADAR.md. Nu opri și nu reporni nimic pe laptop, nu deschide .env. Dacă nu poți asculta audio din acest mediu, spune-mi din primul minut.
```

**Mihai → Claude:** sarcina nr. 1; lucrează direct pe `main`.

## Cum ne sincronizăm

- Înainte de lucru: `git fetch origin "+refs/heads/*:refs/remotes/origin/*"`, citești acest fișier și `SCHIMBARI.md`.
- Pull request mic, des. Înainte: aduci `origin/main`, rulezi testele zonei tale, te uiți la `git status --short`.
- Întrebările le scrii în `docs/echipa/stare/<omul tău>.md`, cu `→ Nume`, și faci push. Nu aștepți răspunsul ca să
  continui: iei varianta cea mai rezonabilă și o notezi.
- Nimic inventat: fără videouri, canale sau cifre de probă în ce vede juriul. Datele de test rămân în teste.
- Cheile nu intră în git și nu se afișează. Cota YouTube de azi e aproape dusă; se reface duminică la 10:00.
