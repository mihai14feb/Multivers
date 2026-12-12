# packages/contracts · sursa adevărului

**Responsabil:** Mihai. Doar el modifică fișierele de aici.

Toată lumea scrie cod pe formele de aici: api, worker-e, interfață.

```
packages/contracts/
├── multivers_contracts/   modelele Pydantic (enums.py, models.py)
├── generated/
│   ├── schema.json        JSON Schema pentru toate modelele
│   └── types.ts           tipurile TypeScript pentru apps/web
├── mocks/                 date de test, aceleași piese și cifre ca în ecranele din canvas
├── scripts/
│   ├── generate.py        modele → generated/
│   └── make_mocks.py      modele → mocks/
└── tests/                 verifică datele de test și limitele
```

## Cum îl folosești

**Python (api, worker-e):**
```
uv pip install -e packages/contracts
```
```python
from multivers_contracts import Variant, VariantType, DEFAULT_PARAMS
```

**TypeScript (apps/web):** importă din `packages/contracts/generated/types.ts`.
```ts
import type { Variant, Clip, JobEvent } from "../../packages/contracts/generated/types";
```

**Date de test:** `mocks/*.json`. Piesa demo e „Noapte pe A2” (`trk_noapte`) de Artist Demo.

| Fișier | Formă | Ecran |
| --- | --- | --- |
| `tracks.json` | `TrackListItem[]` | Piese |
| `track_noapte.json` | `Track` | antetul piesei |
| `variants_noapte.json` | `Variant[]` | Variante |
| `clips_noapte.json` | `Clip[]` | Clipuri |
| `job_karaoke.json`, `job_events.json` | `Job`, `JobEvent[]` | progresul live (simulare SSE) |
| `approval.json` | `Approval` | Aprobarea de pe telefon |
| `radar.json` | `RadarVideo[]` | Radar |
| `goldmine.json` | `GoldmineItem[]` | Mina de aur |
| `release_noapte.json` | `Release` | Lansare |
| `mashup_fits.json` | `MashupFit[]` | Mashup |

## Când se schimbă contractul

Mihai modifică `multivers_contracts/`, apoi rulează:
```
python packages/contracts/scripts/generate.py
python packages/contracts/scripts/make_mocks.py
python -m pytest packages/contracts/tests
```
și anunță echipa.

## Reguli

- Id-urile au prefix: `trk_`, `var_`, `clp_`, `job_`, `apv_`, `rdr_`, `rel_`.
- Timpii sunt ISO 8601 în UTC; duratele în secunde.
- Fișierele sunt chei de stocare (`tracks/{track_id}/...`), niciodată URL-uri. API-ul le servește.
- Stocarea: `make_client()` din `multivers_contracts.storage`. Implicit pe disc, în `data/obiecte` (`MULTIVERS_STORAGE=local`); `MULTIVERS_STORAGE=s3` pentru un server compatibil S3.
- Câmpurile necunoscute sunt refuzate (`extra="forbid"`).

## Endpoint-uri

Documentația interactivă, generată din cod, e la http://localhost:8000/docs când API-ul rulează.

| Metodă | Cale | Primește | Întoarce |
| --- | --- | --- | --- |
| GET | `/tracks` | | `TrackListItem[]` |
| POST | `/tracks` | multipart: `master` (WAV/FLAC), `title`, `artist`, `isrc`, `released_on` | `Track`; pornește analiza, separarea, radarul |
| GET, PATCH | `/tracks/{id}` | `TrackUpdate` | `Track`; PATCH schimbă titlul, artistul, ISRC-ul sau data și reface ISRC-ul și titlul variantelor |
| POST | `/tracks/{id}/footage` | multipart: `files` (MP4/MOV) | `Track` cu `footage_keys` |
| GET | `/tracks/{id}/jobs` | | `Job[]` |
| GET | `/tracks/{id}/variants` | | `Variant[]` |
| POST | `/tracks/{id}/variants` | `VariantsRequest` | `Job[]` (variante și clipuri) |
| GET, PATCH | `/variants/{id}` | `VariantUpdate` | `Variant`; PATCH întoarce `Job` (randare nouă) |
| GET | `/tracks/{id}/clips` | | `Clip[]` |
| GET, PATCH | `/clips/{id}` | `ClipUpdate` | `Clip` (PATCH pornește randarea din nou) |
| POST | `/clips/{id}/hooks` | | `Clip` cu hook nou de la Claude |
| GET | `/jobs/{id}` | | `Job` |
| GET | `/jobs/{id}/events` | | SSE: evenimente `job`, fiecare un `JobEvent` |
| POST | `/tracks/{id}/approval` | | `Approval` (linkul: `/aprobare/{token}` în interfață). Deciziile deja luate rămân în cerere. |
| GET | `/tracks/{id}/approval` | | `Approval`: cea mai nouă cerere a piesei; 404 dacă nu există |
| GET, POST | `/approvals/{token}` | `ApprovalSubmit` | `Approval` (POST îl semnează ML-DSA). Variantele fără răspuns în POST își păstrează decizia de dinainte. |
| GET | `/radar` | `?track_id=&status=` | `RadarVideo[]` |
| POST | `/radar/{id}/action` | `RadarActionIn` | `RadarVideo` |
| POST | `/tracks/{id}/radar/scan` | | `Job` |
| GET | `/goldmine` | `?days=30` | `GoldmineItem[]` |
| GET | `/mashups/fits` | `?track_a_id=` | `MashupFit[]` |
| POST | `/mashups` | `MashupRequest` | `Job` |
| GET, PATCH | `/tracks/{id}/release` | `ReleaseUpdate` | `Release`. În `items`, `canvas_clip_id: null` înseamnă „fără Canvas” și rămâne așa. |
| POST | `/tracks/{id}/release/export` | | `Job` (cere toate aprobările) |
| GET | `/tracks/{id}/master`, `/variants/{id}/audio`, `/clips/{id}/video`, `/clips/{id}/thumb`, `/tracks/{id}/release/download` | | fișierul, gata de pus în `<audio>`, `<video>` sau de descărcat |
| GET | `/health` | | starea serviciilor |

Orice eroare întoarce `ApiError` (`error`, `message`), cu mesajul în română, gata de arătat în interfață.

## Worker-e

Cozile, funcțiile, payload-urile și raportarea progresului sunt în `multivers_contracts/jobs.py`. Exemplul complet e în `docs/echipa/README.md`, „Cum scrie un worker”.
