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
- Fișierele sunt chei MinIO (`tracks/{track_id}/...`), niciodată URL-uri. API-ul face linkuri semnate.
- Câmpurile necunoscute sunt refuzate (`extra="forbid"`).

## Endpoint-uri

| Metodă | Cale | Primește | Întoarce |
| --- | --- | --- | --- |
| GET | `/tracks` | | `TrackListItem[]` |
| POST | `/tracks` | multipart: `master` (fișier) + `TrackCreate` | `Track` + pornește analiza |
| GET | `/tracks/{id}` | | `Track` |
| GET | `/tracks/{id}/variants` | | `Variant[]` |
| POST | `/tracks/{id}/variants` | `VariantsRequest` | `Job[]` |
| PATCH | `/variants/{id}` | `VariantUpdate` | `Job` (randare nouă) |
| GET | `/variants/{id}/audio` | | redirect către linkul semnat |
| GET | `/tracks/{id}/clips` | | `Clip[]` |
| PATCH | `/clips/{id}` | `ClipUpdate` | `Clip` |
| POST | `/clips/{id}/hooks` | | `Clip` (hook nou de la Claude) |
| GET | `/clips/{id}/video` | | redirect către linkul semnat |
| GET | `/jobs/{id}` | | `Job` |
| GET | `/jobs/{id}/events` | | SSE, câte un `JobEvent` |
| POST | `/tracks/{id}/approval` | | `Approval` (linkul nou pentru artist) |
| GET | `/approvals/{token}` | | `Approval` |
| POST | `/approvals/{token}` | `ApprovalSubmit` | `Approval` (semnat ML-DSA) |
| GET | `/radar` | `?track_id=&status=` | `RadarVideo[]` |
| POST | `/radar/{id}/action` | `RadarActionIn` | `RadarVideo` |
| GET | `/goldmine` | `?days=30` | `GoldmineItem[]` |
| GET | `/mashups/fits` | `?track_a_id=` | `MashupFit[]` |
| POST | `/mashups` | `MashupRequest` | `Job` |
| GET | `/tracks/{id}/release` | | `Release` |
| PATCH | `/tracks/{id}/release` | `ReleaseUpdate` | `Release` |
| POST | `/tracks/{id}/release/export` | | `Job` (arhiva ZIP) |

Orice eroare întoarce `ApiError`, cu mesajul în română.
