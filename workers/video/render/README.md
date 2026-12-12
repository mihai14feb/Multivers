# workers/video/render

**Andrei · Claude 20$**

Worker-ul din coada `video`: ia un `ClipJob`, alege secvența, randează cu Remotion, raportează progresul și salvează rezultatul în stocare.

```
render/
├── multivers_render/
│   ├── worker.py      render_clip(job_id, payload), export_release(job_id, payload)
│   └── remotion.py    pornește node/render.mjs și urmărește progresul
├── node/render.mjs    pachetul web al șabloanelor (în cache), serverul local pentru media, randarea
└── tests/
```

## Pornire

```bash
uv pip install -e packages/contracts -e workers/video/clips -e workers/video/render
cd workers/video/remotion && npm install && cd -
rq worker video --url $REDIS_URL
```

Pe Windows (RQ nu are `fork`, iar Redis trebuie să fie 6.2 sau mai nou; `scripts\windows\porneste.cmd` pune Redis 8):

```
rq worker -w rq.worker.SimpleWorker video --url redis://127.0.0.1:6379/0
```

**Criptarea fișierelor:** când `packages/pqcrypto` e instalat în mediul API-ului, fișierele din stocare sunt criptate. Instalează-l atunci și în mediul worker-ului (`uv pip install -e packages/pqcrypto`), altfel citirea variantei dă „e criptat, dar multivers_pqcrypto nu e instalat”. API-ul și worker-ul trebuie să pornească din același repo, ca să găsească aceeași cheie principală.

Are nevoie de `node` (22), `ffmpeg` și `ffprobe` în PATH. Pornește worker-ul din repo, ca stocarea locală să găsească `data/obiecte`.

## Ce face `render_clip`

| Progres | Pas | Ce se întâmplă |
| --- | --- | --- |
| 3 % | Pregătesc materialul | citește varianta cu `get_bytes(store, bucket, variant.audio_key)` |
| 8 % | Aleg cele mai bune secunde | `multivers_clips.best_start`, apoi taie audio-ul pe secvență |
| 14 % | Tai clipul la 9:16 | clipul artistului, dacă există în stocare |
| 20–90 % | Randez clipul · N % | Remotion, șablonul după `clip.template_style` |
| 93 % | Salvez clipul și miniatura | `put_bytes` la `clip.video_key` și `clip.thumb_key` |
| 100 % | Gata | `JobResult(kind="clip")`: clipul cu `status: ready` și `start_sec` ales |

- **Stocarea:** doar prin `multivers_contracts.storage` (`make_client()`, `bucket_name()`, `get_bytes`, `put_bytes`). Fișierele de lucru stau într-un folder temporar și se șterg la final.
- **Clipul artistului:** cheia se ia din `job.track.footage_keys`, cea care se termină în `/{clip.source_file}` (nu se construiește). Dacă nu e acolo sau fișierul lipsește, clipul se randează pe fundalul de rezervă.
- **Hook-ul:** primul din `clip.hooks`; limba lui ajunge în `lang`.
- **Șabloanele:** deocamdată doar „Hook mare”; celelalte stiluri îl folosesc pe el până sunt gata.
- **Rezultatul:** schimbă doar `status`, `start_sec`, `video_key` și `thumb_key`. API-ul ia doar aceste câmpuri; hook-urile, caption-ul și șablonul rămân cum le-a editat omul.
- **Miniatura:** cadrul de la 1 s, cu hook-ul așezat.
- **Erorile:** `status: failed`, cu mesaj în română pentru interfață.

## Ce face `export_release`

Arhiva ZIP a pachetului de lansare, salvată la `release.package_key` (sau `tracks/{track_id}/release/{id}.zip`). Aceeași alcătuire ca în `scripts/worker_demo.py`:

```
manifest.json     manifest_bytes(release), exact octeții semnați
manifest.sig      release.manifest_signature (ML-DSA-65, base64), dacă există
audio/            variantele din release.items, cu titlul de la distribuitor
clipuri/          clipurile care au fișier în stocare
```

## Variabile de mediu

| Variabilă | La ce folosește |
| --- | --- |
| `REDIS_URL` | implicit `redis://127.0.0.1:6379/0` |
| `MULTIVERS_STORAGE`, `MULTIVERS_STORAGE_DIR` | stocarea, citite de `make_client()` |
| `MULTIVERS_REMOTION_DIR` | opțional: alt folder pentru proiectul Remotion |
| `REMOTION_BROWSER_EXECUTABLE` | opțional: un Chrome deja instalat, dacă Remotion nu-și poate descărca browserul |

## Teste

```bash
pytest workers/video/render                      # rapide, fără Remotion
MULTIVERS_E2E=1 pytest workers/video/render -k cap_coada    # randare reală, ~2 minute
```

## Biblioteci

| Bibliotecă | De ce |
| --- | --- |
| `rq`, `redis` | coada `video` și progresul |
| `multivers-clips` | alegerea secvenței și tăierea (din `workers/video/clips`) |
| `fakeredis` (teste) | Redis în memorie pentru teste |

## Urmează (după demo)

- Exportul pentru Spotify Canvas (3–8 secunde, vertical, fără text).
