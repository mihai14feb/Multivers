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

## Înainte de demo, pe laptopul de demo

```bash
python -m multivers_render.preflight                 # programele, Redis, coada video, stocarea
python -m multivers_render.preflight --pregateste    # o dată, cu internet: pachetul web și browserul Remotion
python -m multivers_render.preflight --randare       # un clip de probă de 2 secunde, cap-coadă
```

Fiecare rând spune `OK`, `ATENȚIE` sau `LIPSEȘTE`, cu ce ai de făcut. Prinde și două greșeli ușor de făcut: două worker-e pe coada `video` (cel real și `worker_demo.py`) și fișiere criptate în stocare fără `packages/pqcrypto` instalat.

## Rezerva de filmări, înainte de demo

Cât e net bun, pe laptopul de demo, cu `PIXABAY_API_KEY` în `.env`:

```bash
python -m multivers_render.rezerva          # câte 3 filmări pentru fiecare variantă, în data/stoc (~10–60 MB)
```

Face același lucru și `python -m multivers_render.preflight --pregateste`. La demo, clipurile fără filmarea artistului iau filmări de pe disc.

## Ce face `render_clip`

| Progres | Pas | Ce se întâmplă |
| --- | --- | --- |
| 3 % | Pregătesc materialul | citește varianta cu `get_bytes(store, bucket, variant.audio_key)` |
| 8 % | Aleg cele mai bune secunde | `multivers_clips.best_start`, apoi taie audio-ul pe secvență (și originalul, pentru „Înainte / după”) |
| 14 % | Tai clipul la 9:16 | clipul artistului, dacă există în stocare |
| 20–90 % | Randez clipul · N % | Remotion, șablonul după `clip.template_style` |
| 93 % | Salvez clipul și miniatura | `put_bytes` la `clip.video_key` și `clip.thumb_key` |
| 100 % | Gata | `JobResult(kind="clip")`: clipul cu `status: ready` și `start_sec` ales |

- **Stocarea:** doar prin `multivers_contracts.storage` (`make_client()`, `bucket_name()`, `get_bytes`, `put_bytes`). Fișierele de lucru stau într-un folder temporar și se șterg la final.
- **Clipul artistului:** cheia se ia din `job.track.footage_keys`, cea care se termină în `/{clip.source_file}` (nu se construiește). Dacă nu e acolo sau fișierul lipsește, clipul se randează pe fundalul de rezervă.
- **Filmarea aleasă de om:** dacă `clip.source_file` e de forma `pixabay_<id>_….mp4`, se folosește filmarea aceea (de pe disc sau, după id, de pe Pixabay).
- **Autorul pe clip:** la filmarea de stoc, un rând mic sub caption: „video: Autor / Pixabay” (prop `credit`).
- **Filmarea de rezervă:** când `clip.source` e `pexels` (clipul fără filmarea artistului) și nu există filmare în `footage_keys`, worker-ul ia una de pe Pixabay (`multivers_clips.Stock`, pas „Caut o filmare de rezervă”), în `data/stoc` (`MULTIVERS_STOC_DIR`). Fără cheie și fără nimic descărcat, clipul iese pe fundalul simplu. În rezultat trimite și `source_file` și `license` (furnizorul, autorul, pagina); API-ul le păstrează după ce intră în `WORKER_FIELDS`.
- **Hook-ul:** cel în română, dacă există; altfel primul din `clip.hooks`. Limba lui ajunge în `lang`.
- **Varianta mai scurtă decât clipul:** clipul se oprește odată cu ea. Sub 3 secunde, jobul e refuzat cu un mesaj clar.
- **Programe lipsă:** fără Node sau ffmpeg, eroarea spune ce să instalezi.
- **Randare blocată:** e oprită după `MULTIVERS_RENDER_TIMEOUT` secunde (implicit 600).
- **Șabloanele:** câte unul pentru fiecare `template_style`: Hook mare, Versuri pe ecran, Înainte / după, Reacție.
- **Versuri pe ecran:** worker-ul trimite beat-urile secvenței (`beats`), iar cuvintele hook-ului apar pe ele. Contractul nu are versurile piesei.
- **Înainte / după:** primele secunde (35 % din clip, cel mult 5) sunt din masterul original (`track.master_key`), din același loc al piesei, apoi pornește varianta. `start_sec` e începutul părții de variantă. Dacă masterul lipsește din stocare, clipul iese doar cu varianta.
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

## Cadrul fix, planul de lângă clip și verificarea

Pentru fiecare clip, worker-ul scrie în stocare, lângă video, `tracks/{track_id}/clips/{id}.plan.json`:

```
schema_version   1
status           READY, REVIEW sau FAILED (verificarea fișierului randat + observațiile cadrului)
footage          numele filmării folosite
crop             cadrul ales: stare (OK, LOW_SIGNAL, NO_FIXED_CROP, MANUAL...), sursa, originea, lanțul ffmpeg, dovezile ca numere
locks.crop       true dacă omul a blocat cadrul
verification     fiecare verificare a fișierului randat, cu valoarea găsită și cea așteptată
```

- **Verificarea nu oprește clipul** (implicit): rezultatul se notează, iar clipul se salvează ca până acum. Cu `MULTIVERS_VERIFICARE=strict`, un clip `FAILED` nu se salvează și jobul dă eroare în română.
- **Planul nu poate strica un clip:** dacă lipsește, e stricat, are altă versiune sau nu se poate scrie, clipul se face ca și cum planul n-ar exista.
- **Corecția omului:** `python -m multivers_render.cadru <track_id> <clip_id> --centru 0.7` (0 = stânga, 1 = dreapta) blochează cadrul; se aplică la următoarea randare a clipului. Fără `--centru` arată cadrul de acum; `--deblocheaza` renunță la corecție. E o comandă pentru că în contract nu există încă un câmp pentru cadru.
- **Culorile:** randarea iese acum BT.709 cu interval limitat (`yuv420p`). Înainte ieșea BT.601 „full range” (`yuvj420p`), pe care verificarea îl marchează `REVIEW`. Dacă randarea cu BT.709 eșuează, se reia singură o dată cu setarea veche.
- **În plan nu intră** cadre, fețe sau text: doar numere și coduri.

## Variabile de mediu

| Variabilă | La ce folosește |
| --- | --- |
| `REDIS_URL` | implicit `redis://127.0.0.1:6379/0` |
| `MULTIVERS_STORAGE`, `MULTIVERS_STORAGE_DIR` | stocarea, citite de `make_client()` |
| `MULTIVERS_REMOTION_DIR` | opțional: alt folder pentru proiectul Remotion |
| `MULTIVERS_INCADRARE` | opțional: `mijloc` oprește încadrarea pe dovezi și taie la mijloc (implicit `artist`) |
| `MULTIVERS_VERIFICARE` | opțional: `strict` nu salvează un clip care pică verificarea fișierului randat (implicit doar notează rezultatul lângă clip) |
| `MULTIVERS_RENDER_CULOARE` | opțional: `default` întoarce culorile de dinainte (BT.601 „full range”); implicit `bt709`, standardul pentru HD |
| `PIXABAY_API_KEY` | rezerva de filmări; fără ea se folosesc filmările descărcate deja |
| `MULTIVERS_STOC_DIR` | opțional: unde se păstrează filmările de rezervă (implicit `data/stoc`) |
| `MULTIVERS_RENDER_TIMEOUT` | opțional: după câte secunde e oprită o randare blocată (implicit 600) |
| `MULTIVERS_RENDER_CONCURRENCY` | opțional: câte fire de randare (implicit toate nucleele) |
| (fără variabilă) browserul Remotion | stă în `workers/video/remotion/node_modules/.remotion`; worker-ul pornește `node` din proiectul Remotion, ca să-l găsească acolo oriunde ar fi pornit |
| `REMOTION_BROWSER_EXECUTABLE` | opțional: un Chrome deja instalat, dacă Remotion nu-și poate descărca browserul |

## Viteza

Măsurat pe 2 nuclee, un clip de 15 secunde (450 de cadre): cam 35 s fără filmare și 80–95 s cu filmare. Mai mult de jumătate din timp e aducerea cadrelor din filmare în browser. Randarea folosește toate nucleele, deci pe un laptop cu mai multe nuclee e mai rapidă; pe laptopul de demo nu a fost măsurată. `preflight --randare` arată timpul real de acolo.

Ce am încercat și nu a ajutat: filmare cu fiecare cadru independent și filmare MJPEG. Remotion nu acceptă mai multe fire decât nuclee.

## Teste

```bash
pytest workers/video/render                      # rapide, fără Remotion
MULTIVERS_E2E=1 pytest workers/video/render -k cap_coada    # randare reală a celor 4 stiluri, ~2 minute fiecare
```

## Biblioteci

| Bibliotecă | De ce |
| --- | --- |
| `rq`, `redis` | coada `video` și progresul |
| `multivers-clips` | alegerea secvenței și tăierea (din `workers/video/clips`) |
| `fakeredis` (teste) | Redis în memorie pentru teste |

## Urmează (după demo)

- Exportul pentru Spotify Canvas (3–8 secunde, vertical, fără text).
