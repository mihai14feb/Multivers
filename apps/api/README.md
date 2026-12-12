# apps/api · backend

**Responsabil:** Mihai (Claude) · FastAPI + Pydantic + SQLModel + Redis/RQ + Claude API; fișierele pe disc

Primește încărcările, pune job-urile în cozi, trimite progresul live prin SSE, cere de la Claude textele clipurilor, semnează aprobările și manifestul (prin `packages/pqcrypto`, când e gata) și servește fișierele.

## Pornire locală

Din rădăcina repo-ului:
```
uv venv -p 3.12 .venv && . .venv/bin/activate
uv pip install -e packages/contracts -e "apps/api[dev]"
cd apps/api
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Documentația interactivă a endpoint-urilor: http://localhost:8000/docs
- Fără `DATABASE_URL` folosește SQLite în `apps/api/data/`. Cu Docker, Postgres din `.env`.
- Are nevoie de Redis (`REDIS_URL`).
- Fișierele stau în `data/obiecte` din rădăcina repo-ului (`MULTIVERS_STORAGE=local`). Cu `MULTIVERS_STORAGE=s3` și `MINIO_*`, într-un server compatibil S3.
- Pe Windows: dublu-click pe `scripts/windows/porneste.cmd`.
- La prima pornire, cu baza goală, încarcă datele demo („Noapte pe A2”, 6 piese). Le oprești cu `SEED_DEMO=false`.
- Fără `ANTHROPIC_API_KEY`, hook-urile vin din textele de rezervă. Cu cheie, le scrie `claude-sonnet-5-5`.

Testele: `python -m pytest` din `apps/api`.

## Structură

```
apps/api/app/
├── main.py         aplicația, pornirea, ascultătorul de job-uri
├── domain.py       logica: variante, clipuri, aprobare, lansare, mina de aur
├── routers/        tracks.py, items.py (variante, clipuri, job-uri, fișiere), insights.py
├── services/
│   ├── jobs.py     job-uri: înregistrare, cozi RQ, aplicarea rezultatelor
│   ├── claude.py   hook-uri RO/EN/ES, descriere, șablon (JSON forțat prin tool)
│   ├── files.py    fișierele, prin helperul comun din contract
│   ├── signing.py  ML-DSA-65 prin multivers_pqcrypto
│   └── music.py    compatibilitatea pentru mashup (tempo, roata Camelot)
├── store.py        câte un rând pe entitate, entitatea din contract ca JSON
└── seed.py         datele demo din packages/contracts/mocks
```

## Cum curge un job

1. API-ul creează job-ul (`Job`, stare `queued`) și îl pune în coada RQ potrivită (`JOB_FUNCTIONS` din contract). Primește doar payload-ul, de exemplu `VariantJob` sau `ClipJob`.
2. Worker-ul raportează cu `report()` din contract: progres în Redis și pe canalul `jobs:{id}`.
3. La final trimite `result` (entitatea actualizată). API-ul o salvează, chiar dacă nimeni nu urmărește progresul în interfață.
4. Interfața urmărește `/jobs/{id}/events` (SSE) sau citește `/jobs/{id}`.

Ordinea pentru o piesă nouă:
- **la încărcare:** analiză, separarea pistelor și scanarea radar;
- **apoi:** fiecare variantă așteaptă separarea, iar fiecare clip își așteaptă varianta. Claude scrie textele clipurilor imediat după răspunsul la cerere.

## Fișiere servite de API

`/tracks/{id}/master`, `/variants/{id}/audio`, `/clips/{id}/video`, `/clips/{id}/thumb`, `/tracks/{id}/release/download`. API-ul le decriptează când e cazul, deci interfața le folosește direct în `<audio>` și `<video>`.
