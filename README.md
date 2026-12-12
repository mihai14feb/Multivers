# Multivers

Variante oficiale pentru fiecare piesă (sped up, slowed + reverb, bass boost, acapella, karaoke, mashup), clipuri UGC 9:16 generate automat și un radar pentru variantele neoficiale de pe YouTube.

Echipa **Quaternion** · Hackstage 2026 · 12–13 decembrie, București.

## Structura

```
multivers/
├── apps/
│   ├── web/            Iustin · Next.js, interfața
│   └── api/            Mihai · FastAPI, coada RQ, Claude API
├── workers/
│   ├── audio/          Mihai (GPT) · separare piste, variante, mastering
│   ├── video/          Andrei
│   │   ├── remotion/   șabloanele 9:16 (Claude 200$)
│   │   ├── render/     worker-ul de randare, Spotify Canvas, pachetul ZIP (Claude 20$)
│   │   └── clips/      tăiere pe ritm, rezerva Pexels (GPT)
│   └── radar/          Ana (contul 1) · YouTube, potrivire după metadate, mina de aur
├── packages/
│   ├── contracts/      Mihai · schemele comune și datele de test
│   └── pqcrypto/       Ana (contul 2) · ML-KEM-768 + X25519, ML-DSA-65
├── infra/              Ana (contul 2) · Docker Compose, Caddy, Dockerfile-uri
├── docs/               toți · arhitectura, scenariul demo, pitch
└── scripts/            Mihai · date pentru demo, comenzi utile
```

Fiecare folder are un `README.md` cu responsabilul, ce intră acolo și ce primește sau trimite.

## Cine ce face

| Om | AI | Zona |
| --- | --- | --- |
| Mihai | Claude | `apps/api`, `packages/contracts`, integrarea, merge-urile, pitch-ul |
| Mihai | GPT | `workers/audio` |
| Andrei | Claude 200$ | `workers/video/remotion` |
| Andrei | Claude 20$ | `workers/video/render` |
| Andrei | GPT | `workers/video/clips` |
| Iustin | Claude 20$ | `apps/web`: scheletul, componentele comune, stilurile |
| Iustin | GPT | `apps/web`: Variante, Clipuri, Lansare |
| Iustin | Gemini | `apps/web`: Piese, Încarcă, Mina de aur, Radar, Aprobare |
| Ana | Claude 20$ (1) | `workers/radar` |
| Ana | Claude 20$ (2) | `packages/pqcrypto`, `infra` |

## Reguli

1. Fiecare lucrează doar în folderul lui. Ai nevoie de o schimbare în altă zonă? Îi spui responsabilului.
2. `packages/contracts` e sursa adevărului pentru date și API. Îl schimbă doar Mihai.
3. Fiecare pe branch-ul lui (`iustin/web`, `ana/radar` etc.). Mihai face merge în `main` cam la 2 ore.
4. Întâi drumul demo, cap-coadă: încarci piesa → 3 variante → un clip → aprobare pe telefon → radar. Restul vine după.
5. Fără chei în cod: totul în `.env` (vezi `.env.example`).

Regulile pentru agenți (Claude, GPT, Gemini) sunt în [`AGENTS.md`](AGENTS.md). Contextul fiecărui om, cu prompturile de început pentru agenții lui, e în [`docs/echipa/`](docs/echipa/README.md).

## Pornire

Se completează când e gata `infra/docker-compose.yml`:

```
cp .env.example .env
docker compose -f infra/docker-compose.yml up
```

| Serviciu | Port |
| --- | --- |
| web (Next.js) | 3000 |
| api (FastAPI) | 8000 |
| PostgreSQL | 5432 |
| Redis | 6379 |
| Caddy (HTTPS) | 443 |

Fișierele (audio, video) stau pe disc, în `data/obiecte`, prin `multivers_contracts.storage`. MinIO nu mai are binare open-source, deci nu-l folosim.

Pe Windows, fără Docker: dublu-click pe `scripts/windows/porneste.cmd`. Instalează Redis și Python și pornește API-ul.
