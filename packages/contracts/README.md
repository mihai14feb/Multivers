# packages/contracts · sursa adevărului

**Responsabil:** Mihai. Doar el modifică fișierele de aici.

Toată lumea scrie cod pe formele de aici: api, worker-e, interfață.

```
packages/contracts/
├── schemas/     modelele Pydantic (Track, Variant, Clip, Job, Approval, RadarVideo, Release)
├── generated/   JSON Schema, OpenAPI și tipurile TypeScript, generate din schemas/
└── mocks/       date de test JSON pentru interfață și teste
```

## Variante

`original`, `sped_up`, `slowed_reverb`, `bass_boost`, `acapella`, `karaoke`, `mashup`

## Endpoint-uri (schiță, se finalizează în prima oră)

| Metodă | Cale | Ce face |
| --- | --- | --- |
| POST | `/tracks` | Încarcă masterul și detaliile piesei |
| GET | `/tracks`, `/tracks/{id}` | Catalogul, o piesă |
| POST | `/tracks/{id}/variants` | Pornește generarea variantelor alese → `Job` |
| GET | `/jobs/{id}/events` | Progresul unui job (SSE) |
| GET, PATCH | `/tracks/{id}/clips`, `/clips/{id}` | Clipurile; editarea hook-ului și a șablonului |
| GET, POST | `/approvals/{token}` | Pagina artistului; răspunsul lui, semnat ML-DSA |
| GET, POST | `/radar`, `/radar/{id}/action` | Videourile găsite; revendicare, parteneriat, eliminare |
| GET | `/goldmine` | Piesele cu cerere neoficială |
| POST | `/mashups` | Mashup din două piese → `Job` |
| GET, POST | `/tracks/{id}/release`, `/tracks/{id}/release/export` | Pachetul de lansare |
