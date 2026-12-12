# apps/api · backend

**Responsabil:** Mihai (Claude) · FastAPI + Pydantic + SQLModel + PostgreSQL + Redis/RQ + MinIO

Primește încărcările, pune job-urile în coadă, trimite progresul prin SSE, cere Claude API hook-urile și descrierile și semnează aprobările (prin `packages/pqcrypto`).

## Structură

```
apps/api/
├── app/
│   ├── main.py
│   ├── routers/     tracks, variants, clips, jobs, approvals, radar, goldmine, mashups, release
│   ├── models/      tabelele (SQLModel)
│   ├── services/
│   │   ├── claude.py    hook_text (RO/EN/ES), caption_cta, template_style: JSON pe schemă
│   │   ├── storage.py   MinIO, linkuri semnate, criptare în plic
│   │   └── queue.py     punerea job-urilor în cozi
│   └── settings.py
└── tests/
```

## Cozi

| Coadă | Cine o consumă |
| --- | --- |
| `gpu` | `workers/audio`: separarea pistelor |
| `audio` | `workers/audio`: variante, mastering |
| `video` | `workers/video/render` |
| `radar` | `workers/radar` |

Stările unui job: `queued` → `running` (cu `step` și `progress` 0–100) → `done` sau `failed` (cu `error`).

## Modele Claude

- `claude-sonnet-5-5`: hook-uri, descrieri, alegerea șablonului.
- `claude-haiku-5-5`: clasificarea videourilor din radar.
