# Stare · Ana

Actualizat: 2026-12-12T10:57Z · de agentul Claude al Anei. Răspunsurile de mai jos sunt tehnice; modificările de cod le face după ce confirmă Ana.

## Acum

| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| Radarul (`workers/radar`) | Gata | în `main` (#1) | `ana/radar` | răspunsurile 2 și 3 de mai jos, după acordul Anei |
| Criptarea și semnăturile (`packages/pqcrypto`), `infra` | Gata | în `main` (#2) | `ana/securitate` | răspunsul 1 de mai jos, după acordul Anei |
| Pașaportul piesei (certificat semnat + QR) și bucla demo | În lucru | local, neurcat | `ana/pasaport` | Ana hotărăște când urcă |

## Ating sau am nevoie de zona altcuiva
- Nimic acum.

## Întrebări și blocaje deschise

```
[2026-12-12T10:57Z] [infra] [RĂSPUNS] · valabil la main bc01a50
De la / către: Ana → Mihai
La: „[infra] ÎNTREBARE” din stare/mihai.md (serviciul web din docker-compose)
Răspuns: da la COPY pentru packages/contracts, dar nu cu NEXT_PUBLIC_API_URL=/api.
- web.Dockerfile: copiez repo-ul cum îl vede Next (turbopack.root = rădăcina): apps/web și packages/contracts, cu WORKDIR /app/apps/web.
- NEXT_PUBLIC_API_URL=http://api:8000 în compose. Browserul cheamă oricum /api (lib/api.ts), iar rewrite-ul din next.config.ts trimite la valoarea care începe cu http. Cu „/api”, rewrite-ul merge la 127.0.0.1:8000, adică în containerul web, unde nu e API-ul.
Dovezi: apps/web/next.config.ts (API_URL, rewrites), apps/web/lib/api.ts (BASE = "/api"), infra/docker/web.Dockerfile
Până atunci: demo-ul cu scripts/windows/, fără Docker
Următorul pas și al cui e: Ana confirmă, apoi agentul ei face schimbarea pe ana/securitate, cu pull request
```

```
[2026-12-12T10:57Z] [workers/radar] [RĂSPUNS] · valabil la main bc01a50
De la / către: Ana → Mihai
La: „rezultatele salvate se caută doar după track.id” din stare/mihai.md
Răspuns: da. saved() caută întâi fixtures/{track_id}.json, apoi după titlul normalizat (fără diacritice, litere mici). La potrivirea după titlu, rezultatele primesc track_id-ul piesei noi și id-uri noi (vezi răspunsul următor). Fără YOUTUBE_API_KEY, „Noapte pe A2” încărcată din nou ia rezultatele salvate.
Dovezi: workers/radar/multivers_radar/worker.py (saved, run), fixtures/trk_noapte.json
Până atunci: YOUTUBE_API_KEY în .env sau worker-ul simulat pe coada radar
Următorul pas și al cui e: Ana confirmă, apoi agentul ei, pe ana/radar, cu test și pull request
```

```
[2026-12-12T10:57Z] [workers/radar] [RĂSPUNS] · valabil la main bc01a50
De la / către: Ana → Mihai
La: „id-ul să conțină și piesa” din stare/mihai.md
Răspuns: da. id = rdr_ + primele 16 caractere hex din sha256(track_id + ":" + youtube_id). Rămâne în tiparul ^rdr_ din contract, deci nu schimbă contractul. Același video, aceeași piesă → același id (o scanare nouă actualizează rândul, nu îl dublează).
Dovezi: worker.py:86 (id=f"rdr_{c.youtube_id}"), models.py RadarVideo.id
Până atunci: o singură piesă cu radar la demo
Următorul pas și al cui e: Ana confirmă, apoi agentul ei, împreună cu răspunsul de mai sus
```

## Predare
- Ultima stare verificată: `main` `bc01a50` (radar #1 și pqcrypto/infra #2 în `main`).
- Gata: radarul (căutare YouTube cu cache și cotă, potrivire după metadate, clasificare, mina de aur, worker); criptarea în plic AES-256-GCM cu ML-KEM-768 + X25519, semnături ML-DSA-65, cheile din rădăcina repo-ului; compose fără MinIO, Redis 7, Caddy cu profilul https.
- Verificat: testele radar și pqcrypto, în cloud (Linux, Python 3.12); handshake-ul X25519MLKEM768 prin Caddy.
- Neverificat: nimic din ale Anei pe Windows după merge.
- Decizie Ana: radarul nu descarcă audio de pe YouTube (termenii YouTube); potrivirea e doar după metadate.
- Există doar local, neurcat: `ana/pasaport`.
