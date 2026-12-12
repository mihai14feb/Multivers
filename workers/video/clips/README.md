# workers/video/clips

**Andrei · GPT**

Pachetul Python `multivers_clips`: alege secvența din variantă și taie materialul. Îl folosește worker-ul din `render/`.

| Funcție | Ce face |
| --- | --- |
| `best_start(wav, window_sec=15)` | De unde încep cele mai bune 15 secunde: partea cu cea mai multă energie (refrenul, drop-ul), pornită pe un beat. |
| `pick_start(energy, onset, hop_sec, beat_times)` | Calculul din spate, fără fișiere (ușor de testat). Scor: 70 % energie, 30 % densitatea atacurilor. |
| `cut_audio(src, dst, start_sec, duration_sec)` | Secvența aleasă, ca WAV. Fără fade la început, ca primul beat să rămână întreg. |
| `cut_video(src, dst, duration_sec)` | Clipul artistului la 1080 × 1920, 30 fps, tăiat centrat. Un clip mai scurt decât secvența se reia. |
| `crop_filter(w, h)` | Filtrul ffmpeg pentru 9:16, din orice raport. |
| `thumbnail(src, dst, at_sec)` | Miniatura JPEG. |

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

## Urmează (după demo)

- Rezerva Pexels: căutare după starea piesei, cu licența și autorul salvate în fișa clipului.
- Crop centrat pe subiect, nu pe mijlocul cadrului.
