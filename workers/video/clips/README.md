# workers/video/clips

**Andrei · GPT**

Pachetul Python `multivers_clips`: alege secvența din variantă și taie materialul. Îl folosește worker-ul din `render/`.

| Funcție | Ce face |
| --- | --- |
| `best_start(wav, window_sec=15)` | De unde încep cele mai bune 15 secunde: partea cu cea mai multă energie (refrenul, drop-ul), pornită pe un beat. |
| `pick_start(energy, onset, hop_sec, beat_times)` | Calculul din spate, fără fișiere (ușor de testat). Scor: 70 % energie, 30 % densitatea atacurilor. |
| `cut_audio(src, dst, start_sec, duration_sec)` | Secvența aleasă, ca WAV. Fără fade la început, ca primul beat să rămână întreg. |
| `cut_video(src, dst, duration_sec, follow_subject=True, manual_center=None, decision=None)` | Clipul artistului la 1080 × 1920, 30 fps, cu un singur cadru fix pe tot clipul. Întoarce hotărârea (`CropDecision`). Un clip mai scurt decât secvența se reia. |
| `decide_crop(src, start_sec, duration_sec, mode="artist", manual_center=None)` | Cadrul fix ales pe dovezi (fețe, mișcare), cu starea și motivul. La dovezi slabe: mijlocul. |
| `crop.geometry`, `origin_for_target`, `feasible_interval`, `filter_chain` | Geometria: dimensiunile după scalare, originea pentru o țintă, între ce origini încap subiectele, lanțul ffmpeg. |
| `crop_filter(w, h, center_x=0.5)` | Lanțul ffmpeg pentru 9:16, din orice raport, cu cadrul pus la `center_x`. |
| `verify_export(mp4, expected_sec, profile)` | Verifică fișierul randat: READY, REVIEW sau FAILED, cu fiecare verificare în parte. |
| `python -m multivers_clips.reels` | Reels dintr-o înregistrare cu sunetul ei: interval, momente bune sau capitole. |
| `python -m multivers_clips.masoara` | Cât durează încadrarea pe calculatorul acesta și ce hotărăște. |
| `thumbnail(src, dst, at_sec)` | Miniatura JPEG. |
| `Stock(cache_dir).find(variant_type, seed, min_sec)` | Rezerva: o filmare gratuită de pe Pixabay pentru clipul fără filmarea artistului, cu autorul și pagina sursei. |
| `Stock.prefetch(per_variant=3)` | Descarcă dinainte filmările propuse pentru fiecare variantă (pe net bun). |
| `Stock.candidates(variant_type)` | Filmările propuse, fără descărcare: id, autor, pagină, miniatură, `source_file`. Pentru un ecran de alegere. |
| `Stock.by_source_file(name)` | Filmarea aleasă de om (`pixabay_<id>_….mp4`): de pe disc sau, după id, de pe Pixabay. |

```bash
uv pip install -e workers/video/clips
pytest workers/video/clips
```

Are nevoie de `ffmpeg` și `ffprobe` în PATH.

## Biblioteci

| Bibliotecă | De ce |
| --- | --- |
| `librosa` | energia, atacurile și beat-urile variantei |
| `numpy` | calculul scorului pe ferestre |
| `soundfile` | citirea și scrierea WAV (o folosește și librosa) |
| `onnxruntime` (opțional, `pip install -e "workers/video/clips[fete]"`) | rulează detectorul de fețe pentru încadrare. E deja instalat pentru partea audio. Fără el, încadrarea merge doar pe mișcare. |

Modelul de fețe e în repo: `multivers_clips/models/face-rfb-320.onnx` (1,3 MB, Ultra-Light-Fast-Generic-Face-Detector RFB-320, licență MIT, textul ei e alături). Rulează pe calculator, fără internet. Vede fețe, nu recunoaște persoane.

## Încadrarea: un singur cadru fix 9:16 pe clip

O filmare lată (16:9) tăiată la 9:16 păstrează 31,6 % din lățime. `framing.py` alege care parte, o singură dată pentru tot clipul (un cadru care se plimbă arată tremurat).

**Dovezile, în ordine:**

1. **Fețe.** Detectorul local se uită la cel mult 32 de cadre din bucata folosită. Dacă nu găsește pe nimeni, mai trece o dată, pe 5 cadre tăiate în 9 bucăți care se suprapun: de două ori mai mult detaliu, pentru planurile largi (nota `SMALL_FACES`). O față contează dacă apare în cel puțin 30 % din cadre și în cel puțin 3. Cadrul ține cont și de umeri (1,5 lățimi de față în fiecare parte).
2. **Mișcare**, doar când nu sunt fețe: cel puțin 80 % din mișcare trebuie să fie într-un loc care încape în cadru, în același loc în cel puțin 70 % din timp. Un cadru ales doar pe mișcare cere mereu o privire de om.
3. **Culoarea pielii** adaugă cel mult 5 % la încredere. Nu mută niciodată cadrul.
4. **Mijlocul nu e o dovadă.** E doar locul unde rămâne cadrul când dovezile nu ajung.

**Stările hotărârii** (`CropDecision.status`):

| Stare | Ce înseamnă | Unde e cadrul |
| --- | --- | --- |
| `OK` | subiectul încape într-un cadru fix | pe subiect |
| `LOW_SIGNAL` | nicio dovadă destul de bună | la mijloc |
| `NO_FIXED_CROP` | subiectele nu încap în același cadru și niciunul nu e clar principal, sau subiectul traversează toată filmarea | la mijloc, de văzut de un om |
| `MANUAL` | l-a pus omul | unde a cerut |
| `OFF` | analiza e oprită (`MULTIVERS_INCADRARE=mijloc`) | la mijloc |
| `NOT_NEEDED` | filmarea e deja verticală | întreaga filmare |

Note posibile: `SMALL_FACES` (fețele au fost găsite abia la a doua trecere), `TIGHT` (umerii nu încap, fețele da), `SECONDARY_OUT` (a doua persoană rămâne pe dinafară; principalul are de cel puțin 2 ori scorul ei), `CLAMPED` (corecția omului a fost oprită la marginea filmării), `READ_ERROR` (filmarea nu s-a putut citi).

**Geometria** (`crop.py`), în pixelii filmării scalate, cu C = 1080 și W = lățimea după scalare:

- originea pentru o țintă x: cel mai apropiat număr par de `x · 1920 / înălțime − 540`, oprit între 0 și W − C;
- toate subiectele încap dacă `leftMin = max(0, max(R − C)) ≤ leftMax = min(W − C, min(L))`;
- pe 1920 × 1080: ținta 360 → 100, 960 → 1166, 1560 → 2234, iar lanțul e `scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:100:0,format=yuv420p`.

**Limite cunoscute:**

- Fețele mai înguste de circa 1,5–2 % din lățimea filmării (≈ 30–40 px la 1080p) nu sunt văzute: planurile foarte largi rămân la mijloc.
- Din filmare se citesc cel mult 120 de cadre (640 × 480), oricât de lungă e bucata: 2 pe secundă la bucățile scurte, mai rar la cele lungi.
- Viteza, 30 s de 1920 × 1080, pe 2 nuclee (`python -m multivers_clips.masoara`): 0,95–1,05 s la filmările cu un cadru-cheie pe secundă (telefon); 2,1 s la cele cu cadre-cheie rare, unde decodarea singură ia 1,4 s. A doua trecere adaugă 0,3 s, doar la filmările fără fețe văzute.
- Detectorul vede fețe, nu mâini sau instrumente. Un chitarist filmat de la gât în jos se încadrează doar dacă se mișcă.
- Verificat pe filmări sintetice și pe o poză de probă pusă pe fundal. **Nu e verificat pe filmări reale cu artiști.**

**Revenire:** `MULTIVERS_INCADRARE=mijloc` în `.env` întoarce tăierea la mijloc pentru toate clipurile, fără alt pas. Pentru un singur clip: `python -m multivers_render.cadru <track> <clip> --centru 0.5`.

## Reels dintr-o înregistrare cu sunetul ei

`python -m multivers_clips.reels <înregistrare>` taie Reels dintr-un concert sau interviu filmat, cu sunetul lui. Lucrează doar pe calculatorul acesta: nu urcă, nu publică și nu trimite nimic.

| Mod | Ce face |
| --- | --- |
| `--mod interval --de-la 23 --pana-la 34` | Intervalul tău, neschimbat. Primește avertismente dacă începe sau se termină în mijlocul unui moment. |
| `--mod momente` | Momentele bune: cel mult unul din fiecare capitol, între două limite curate, între `--min` (8 s) și `--max` (20 s). |
| `--mod capitole` | Toată înregistrarea, tăiată la schimbările vorbire ↔ muzică. |

În folderul de ieșire (implicit `data/reels/<nume>`, ignorat de git): `plan.json`, câte un `.mp4` și un `.jpg` de previzualizare pentru fiecare clip (trei cadre din filmare cu dreptunghiul cadrului) și `raport.json`. Cu `--doar-plan` se fac doar planul și previzualizările.

**Linia de timp** (`timeline.py`) adună ce se aude și ce se vede: bucăți de vorbire, muzică, liniște sau „nesigur”, fiecare cu încrederea ei, și limitele unde se poate tăia curat (schimbarea vorbire/muzică, pauze, schimbări de intensitate în muzică, tăieturi de montaj).

- **Unde începe un moment:** în pauza dinainte, cu 0,12 s înaintea primului sunet, ca prima silabă sau primul beat să rămână întregi.
- **Unde se termină:** după ce s-a stins coada ultimului sunet (cel puțin 0,25 s din pauză).
- **Fără transcriere:** proiectul nu are transcriere, deci „vorbire” înseamnă „sună a vorbire” (pauze dese între silabe). Planul poartă nota `NO_TRANSCRIPT`, iar încrederea e cel mult 0,85. Ce nu e clar rămâne „nesigur” și nu se alege singur.

**Planul** (`plan.py`) are versiune (`schema_version: 1`) și amprenta înregistrării. `--blocheaza interval|cadru|tot` (cu `--clip <id>` pentru un singur clip) păstrează alegerea ta la rulările următoare; `--centru 0.7` pune cadrul unde vrei. Un plan al altei înregistrări sau cu altă versiune e refuzat cu mesaj, nu refolosit pe tăcute.

## Verificarea fișierului randat

`verify.py` se uită la fișierul de pe disc, nu la ce am cerut să se randeze.

| Stare | Când |
| --- | --- |
| `READY` | fișierul respectă profilul și momentul și cadrul nu au observații |
| `REVIEW` | se redă, dar un om trebuie să se uite: fără faststart, alt număr de cadre pe secundă, culori „full range”, peste 90 s, cadre negre, durată cu peste 0,1 s diferență, avertismente la moment sau la cadru |
| `FAILED` | nu se publică: nu se citește, nu e 1080 × 1920, alt codec, pixeli nepătrați, fără sunet, erori la decodare, sub 3 s, durată cu peste 0,5 s diferență |

Profilul `instagram_reels` urmează pagina de ajutor Instagram „Reels Resolution and Size”. Verificarea controlează: 1080 × 1920, pixeli pătrați, H.264 High progresiv, 4:2:0 cu interval limitat, 30 de cadre pe secundă constante, sunet AAC stereo la 48 kHz, indexul la începutul fișierului, decodare fără erori. Unealta de Reels mai codează, fără să fie verificat după aceea: 2 cadre B la rând și grup de cadre închis de o jumătate de secundă. Pragurile de durată (3 s, 90 s) sunt ale noastre. Nimic nu se publică automat: `READY` înseamnă doar că fișierul e bun de dat mai departe de un om.

## Rezerva de filmări: Pixabay

Pexels nu mai dă chei noi pentru API („New API key issuance is currently paused”, pe pexels.com/api, 2026-12-12), așa că rezerva folosește Pixabay.

- **Cheia:** `PIXABAY_API_KEY` în `.env`. Se ia gratuit: cont pe pixabay.com, apoi cheia apare pe pixabay.com/api/docs, la „key (required)”.
- **Ce caută:** starea variantei, în imagini fără oameni în prim-plan (`QUERIES` în `stock.py`): slowed + reverb → „night city rain”, sped up → „neon city night”, bass boost → „concert lights” și așa mai departe. Doar filmări reale (`video_type=film`), `safesearch=true`.
- **Ce alege:** filmările de cel puțin 10 secunde, cele verticale primele; dintre primele 3, una după id-ul clipului (același clip, aceeași filmare; clipuri diferite, filmări diferite). Dacă aceea nu e pe disc, dar alta dintre cele 3 este, o folosește pe aceea: la demo nu se așteaptă după Wi-Fi. Varianta cea mai mică ce rămâne clară după tăierea la 9:16 (cel puțin 1080 de linii), sub 60 MB.
- **Regulile Pixabay:** căutările se păstrează 24 de ore; filmările se descarcă la noi, nu se leagă direct; autorul și pagina filmării merg în fișa clipului.
- **Fără internet sau fără cheie:** ia o filmare descărcată deja (`data/stoc/filmari`, cu autorul în fișierul `.json` de lângă). Dacă nu e niciuna, clipul iese pe fundalul simplu.
- **Cheia nu apare** în mesajele de eroare.

## Urmează (după demo)

- Verificarea încadrării pe filmări reale cu artiști și reglarea pragurilor.
- Fețe mici (planuri largi): detector la rezoluție mai mare, pe bucăți de cadru.
- Transcriere, ca „vorbire” să însemne cuvinte, nu doar cum sună.
- Mutarea cadrului cu mouse-ul în aplicație (câmp în contract + ecran).
