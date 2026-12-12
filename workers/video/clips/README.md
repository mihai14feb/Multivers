# workers/video/clips

**Andrei · GPT**

Pachetul Python `multivers_clips`: alege secvența din variantă și taie materialul. Îl folosește worker-ul din `render/`.

| Funcție | Ce face |
| --- | --- |
| `best_start(wav, window_sec=15)` | De unde încep cele mai bune 15 secunde: partea cu cea mai multă energie (refrenul, drop-ul), pornită pe un beat. |
| `pick_start(energy, onset, hop_sec, beat_times)` | Calculul din spate, fără fișiere (ușor de testat). Scor: 70 % energie, 30 % densitatea atacurilor. |
| `cut_audio(src, dst, start_sec, duration_sec)` | Secvența aleasă, ca WAV. Fără fade la început, ca primul beat să rămână întreg. |
| `cut_video(src, dst, duration_sec, follow_subject=True)` | Clipul artistului la 1080 × 1920, 30 fps, cu cadrul vertical pus pe artist (`framing.py`). Un clip mai scurt decât secvența se reia. |
| `framing.subject_center(src, w, h)` | Unde e artistul pe orizontală (0–1): piele, mișcare și o preferință ușoară pentru mijloc. |
| `crop_filter(w, h, center_x=0.5)` | Filtrul ffmpeg pentru 9:16, din orice raport, cu cadrul pus la `center_x`. |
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

## Încadrarea pe artist

O filmare lată (16:9) tăiată la 9:16 păstrează doar o treime din lățime. `framing.py` alege treimea în care e artistul, fără biblioteci noi (doar ffmpeg și numpy):

1. Din bucata folosită în clip, 2 cadre pe secundă, la 160 px lățime (sub o secundă de lucru).
2. Fiecare coloană primește un scor: **piele** (YCbCr: Cb 77–127, Cr 133–173, cu greutate mai mare sus, unde stau fețele) 60 % și **mișcare** (diferența dintre cadre) 40 %, apoi o preferință ușoară pentru mijloc.
3. Se alege fereastra cu cel mai mare scor, iar cadrul se centrează pe „greutatea” artistului din ea. Cadrul e fix pe tot clipul.
4. Dacă fereastra aleasă nu e cu cel puțin 12 % mai bună decât mijlocul, rămâne mijlocul. Filmările deja verticale nu se mută.

Limite: nu recunoaște fețe ca un model; un fundal în culoarea pielii cu o mișcare puternică pe o parte îl poate păcăli. `MULTIVERS_INCADRARE=mijloc` în `.env` întoarce tăierea la mijloc.

## Rezerva de filmări: Pixabay

Pexels nu mai dă chei noi pentru API („New API key issuance is currently paused”, pe pexels.com/api, 2026-12-12), așa că rezerva folosește Pixabay.

- **Cheia:** `PIXABAY_API_KEY` în `.env`. Se ia gratuit: cont pe pixabay.com, apoi cheia apare pe pixabay.com/api/docs, la „key (required)”.
- **Ce caută:** starea variantei, în imagini fără oameni în prim-plan (`QUERIES` în `stock.py`): slowed + reverb → „night city rain”, sped up → „neon city night”, bass boost → „concert lights” și așa mai departe. Doar filmări reale (`video_type=film`), `safesearch=true`.
- **Ce alege:** filmările de cel puțin 10 secunde, cele verticale primele; dintre primele 3, una după id-ul clipului (același clip, aceeași filmare; clipuri diferite, filmări diferite). Dacă aceea nu e pe disc, dar alta dintre cele 3 este, o folosește pe aceea: la demo nu se așteaptă după Wi-Fi. Varianta cea mai mică ce rămâne clară după tăierea la 9:16 (cel puțin 1080 de linii), sub 60 MB.
- **Regulile Pixabay:** căutările se păstrează 24 de ore; filmările se descarcă la noi, nu se leagă direct; autorul și pagina filmării merg în fișa clipului.
- **Fără internet sau fără cheie:** ia o filmare descărcată deja (`data/stoc/filmari`, cu autorul în fișierul `.json` de lângă). Dacă nu e niciuna, clipul iese pe fundalul simplu.
- **Cheia nu apare** în mesajele de eroare.

## Urmează (după demo)

- Crop centrat pe subiect, nu pe mijlocul cadrului.
