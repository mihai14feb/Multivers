# Echipa Multivers · începe aici

Pagina de pornire pentru oameni și pentru agenți. Răspunde la: ce construim, cine ce face, ce s-a schimbat, ce e blocat și cum preiei lucrul altcuiva.

| Vrei să afli | Deschide |
| --- | --- |
| **Acum, până la jurizare: radarul. Cine ce face** | **[RADAR.md](RADAR.md)** |
| Ce construim, unde e codul, cum verifici | [PROIECT.md](PROIECT.md) |
| Ce reguli se aplică și cine le poate schimba | [DIRECTIVE.md](DIRECTIVE.md) |
| Cine ce face acum, ce e blocat, ce așteaptă răspuns | [stare/](stare/README.md), câte un fișier pe om |
| Ce s-a schimbat pentru toți (contract, stocare, reguli) și ce decizii s-au luat | [SCHIMBARI.md](SCHIMBARI.md) |
| Cum scrii o întrebare, un blocaj, o predare; prompturi pentru agenți | [SABLOANE.md](SABLOANE.md) |
| Contextul tău și prompturile de început | fișierul tău, din tabelul de mai jos |

**Patru drumuri scurte**

- **Încep lucrul:** `git fetch origin`, citești [SCHIMBARI.md](SCHIMBARI.md) de la ultima ta vizită, apoi [stare/](stare/README.md) pentru oamenii de care depinzi.
- **Ce s-a schimbat?** `git log --oneline <ultimul commit văzut>..origin/main` pentru tot; [SCHIMBARI.md](SCHIMBARI.md) pentru ce te obligă să faci ceva.
- **Am nevoie de ajutor:** scrii întrebarea în fișierul tău din `stare/`, cu formatul din [SABLOANE.md](SABLOANE.md), faci push și îi spui omului. Răspunsul îl treci tot acolo.
- **Predau lucrul:** completezi „Predare” în fișierul tău din `stare/`: ce e gata, ce a fost verificat și unde, ce a rămas, primul pas următor.

Pe site-ul GitHub: deschizi folderul `docs/echipa`, iar pagina aceasta apare sub lista de fișiere. Starea proaspătă a cuiva e pe branch-ul lui (alegi branch-ul din stânga sus), nu neapărat în `main`.

Ce nu face acest folder: nu anunță pe nimeni și nu rezervă fișiere. O notă scrisă doar local nu o vede nimeni până la `git push`.

## Contextul fiecărui om

Câte un fișier pentru fiecare om. Agentul tău (Claude, GPT sau Gemini) îl citește la începutul fiecărei sesiuni, ca să știe cine ești, ce ai de făcut și ce nu are voie să atingă.

| Om | Fișier |
| --- | --- |
| Mihai | [mihai.md](mihai.md) |
| Andrei | [andrei.md](andrei.md) |
| Iustin | [iustin.md](iustin.md) |
| Ana | [ana.md](ana.md) |

## Cum îl folosești

1. Deschizi agentul în rădăcina repo-ului.
2. Lipești promptul de început pentru agentul respectiv, din fișierul tău.
3. Când agentul începe să uite ce face, sau după ce ai deschis o sesiune nouă, îi spui iar: „Citește AGENTS.md și docs/echipa/<numele tău>.md”.

Claude Code citește singur `CLAUDE.md`, Gemini CLI citește `GEMINI.md`, iar Codex citește `AGENTS.md`. Fișierul tău din `docs/echipa/` trebuie să i-l dai tu.

## Deciziile comune (aceleași pentru toți)

**Fișierele, toate criptate prin `packages/pqcrypto`.** Stau pe disc, în `data/obiecte` din rădăcina repo-ului. Le citești și le scrii doar prin `multivers_contracts.storage` (MinIO nu mai are binare open-source, deci nu-l folosim):

```
tracks/{track_id}/master.wav
tracks/{track_id}/stems/vocals.wav, instrumental.wav
tracks/{track_id}/variants/{variant_type}.wav
tracks/{track_id}/clips/{clip_id}.mp4, {clip_id}.jpg
tracks/{track_id}/release/{release_id}.zip
```

**Variantele:** `original`, `sped_up`, `slowed_reverb`, `bass_boost`, `acapella`, `karaoke`, `mashup`

**Cozile RQ:** `gpu`, `audio`, `video`, `radar`

**Progresul unui job:** worker-ul scrie în Redis, în hash-ul `job:{job_id}`, câmpurile `status`, `step`, `progress` (0–100) și `error`. Apoi publică pe canalul `jobs:{job_id}`. API-ul îl trimite mai departe interfeței prin SSE.

**Stările unui job:** `queued` → `running` → `done` sau `failed`

Formele exacte ale datelor sunt în `packages/contracts`. Dacă ceva de aici diferă de contract, contractul câștigă.

## Cum scrie un worker (audio, video, radar)

Toate worker-ele sunt Python, consumă cozile RQ și folosesc contractul:
```
uv pip install -e packages/contracts
rq worker audio --url $REDIS_URL        # sau gpu, video, radar
```
Pe Windows, RQ nu are `fork`: pornești worker-ul cu `rq worker -w rq.worker.SimpleWorker audio --url redis://127.0.0.1:6379/0`. Redis trebuie să fie 6.2 sau mai nou (`scripts/windows/porneste.cmd` pune Redis 8).

**Funcțiile** (`JOB_FUNCTIONS` din `multivers_contracts/jobs.py`) au toate semnătura `def nume(job_id: str, payload: dict) -> None`:

| Coadă | Funcție | Payload | Rezultat trimis |
| --- | --- | --- | --- |
| `audio` | `multivers_audio.worker.analyze` | `AnalyzeJob` | `Track` cu bpm, key, duration_sec |
| `gpu` | `multivers_audio.worker.separate` | `SeparateJob` | `Track` (pistele în `tracks/{id}/stems/`) |
| `audio` | `multivers_audio.worker.render_variant` | `VariantJob` | `Variant` cu status `ready`, bpm, lufs, duration_sec |
| `audio` | `multivers_audio.worker.render_mashup` | `MashupJob` | `Variant` de tip mashup |
| `video` | `multivers_render.worker.render_clip` | `ClipJob` | `Clip` cu status `ready` (și `start_sec` ales) |
| `video` | `multivers_render.worker.export_release` | `ReleaseExportJob` | `Release` (ZIP în `package_key`) |
| `radar` | `multivers_radar.worker.scan` | `RadarScanJob` | listă de `RadarVideo` |

**Un worker tipic:**
```python
from multivers_contracts import VariantJob, JobResult, report
from multivers_contracts.storage import bucket_name, get_bytes, make_client, put_bytes

store, bucket = make_client(), bucket_name()  # o dată, la pornirea worker-ului

def render_variant(job_id: str, payload: dict) -> None:
    job = VariantJob.model_validate(payload)
    report(redis, job_id, status="running", progress=10, step="Schimb tempo-ul")
    master = get_bytes(store, bucket, job.track.master_key)  # sau pistele din job.stems
    ...  # procesezi, apoi put_bytes(store, bucket, job.variant.audio_key, wav, "audio/wav")
    done = job.variant.model_copy(update={"status": "ready", "lufs": -14.0, "bpm": 154.0, "duration_sec": 160.0})
    report(redis, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="variant", data=done.model_dump(mode="json")))
```
La eroare: `report(redis, job_id, status="failed", progress=0, error="Mesaj în română, cu soluția.")`.

**Reguli:**
- Fișierele se citesc și se scriu doar cu `get_bytes` și `put_bytes` din `multivers_contracts.storage`: ele criptează și decriptează la fel peste tot.
- Worker-ul nu atinge baza de date. API-ul salvează rezultatul trimis.
- Din rezultat, API-ul ia doar câmpurile calculate de worker. Restul rămân cum le-a lăsat omul între timp:
  - `Track`: `bpm`, `key`, `duration_sec`;
  - `Variant`: `status`, `audio_key`, `bpm`, `lufs`, `duration_sec`;
  - `Clip`: `status`, `start_sec`, `video_key`, `thumb_key`;
  - `Release`: `package_key`;
  - `RadarVideo`: tot, mai puțin `status` (decizia omului).
- Filmările artistului sunt în `track.footage_keys` (`tracks/{track_id}/footage/{nume}`). Clipul are în `source_file` doar numele: cheia o iei din `footage_keys`, cea care se termină în `/{source_file}`.
- Până e gata worker-ul tău, `scripts/worker_demo.py` face job-urile cozii tale cu date de test (`--cozi video`, de exemplu).
- Textele din `step` și `error` sunt în română: interfața le arată ca atare.
