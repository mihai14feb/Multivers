# infra · rularea

**Responsabil:** Ana (Claude, contul 2)

```
infra/
├── docker-compose.yml   web, api, worker-e, postgres, redis
├── caddy/Caddyfile      HTTPS cu schimb de chei X25519MLKEM768
└── docker/              Dockerfile-urile serviciilor
```

Fără MinIO: fișierele stau pe disc, în `data/obiecte` din rădăcina repo-ului.

## Unde rulează

Local, pe un singur calculator, cu `docker compose up`. Interfața se deschide la `http://localhost:3000`. Fără deploy, tunel sau domeniu.

- Telefonul pentru aprobare intră din același Wi-Fi, pe adresa laptopului (`http://192.168.x.x:3000`).
- Caddy cu HTTPS post-cuantic e opțional, ultimul pas.

## Pornire

Din rădăcina repo-ului:

```
docker compose -f infra/docker-compose.yml up --build
```

Pornește `postgres`, `redis` (7.4; RQ are nevoie de LMOVE), `chei`, `api` și worker-ele `audio`, `video`, `radar`.

- `chei` creează cheia principală o singură dată, în `data/keys/multivers_master_key`, înainte de api și worker-e, ca toate să folosească aceeași cheie.
- `data/obiecte` și `data/keys` sunt montate în api și în toate worker-ele, cu `MULTIVERS_STORAGE=local` și `MULTIVERS_STORAGE_DIR=/app/data/obiecte`.
- Restul variabilelor (cheia Claude, YouTube) vin din `.env`, dacă există.
- Profiluri în plus, cu `--profile`:
  - `web`: interfața, la `http://localhost:3000`. Browserul (și telefonul) cheamă `/api`, iar Next trimite cererile la `NEXT_PUBLIC_API_URL`, implicit `http://api:8000`. Nu pune `/api` aici: în container, `/api` ar merge la `127.0.0.1:8000`, unde nu e API-ul. Pentru codul QR de aprobare dai și adresa laptopului din Wi-Fi, altfel interfața din container pune în QR adresa containerului (172.x), la care telefonul nu ajunge: `NEXT_PUBLIC_WEB_URL=http://192.168.1.20:3000 docker compose -f infra/docker-compose.yml --profile web up` (în PowerShell: `$env:NEXT_PUBLIC_WEB_URL="http://192.168.1.20:3000"` înainte). Se citește la pornirea containerului (`next dev`);
  - `gpu`: un worker separat pe coada `gpu`, cu placa NVIDIA;
  - `https`: Caddy, cu HTTPS și schimb de chei X25519MLKEM768 (post-cuantic): interfața la `https://localhost`, API-ul la `https://localhost:8443`. Certificatul e local, deci browserul cere o dată să-l accepți;
  - `demo`: worker-ul simulat (`scripts/worker_demo.py`). Nu-l porni peste worker-ele reale pe aceleași cozi.

Worker-ele își iau bibliotecile din `pyproject.toml`-ul folderului lor, când există.

## Plan B

Dacă pică ceva la eveniment:
- worker-ul audio merge și pe CPU (mai încet), cu modelul Demucs;
- radarul are rezultate salvate pentru demo;
- dacă Wi-Fi-ul blochează telefonul, aprobarea se arată din browserul laptopului, cu fereastra îngustă;
- există un video înregistrat cu demo-ul complet.
