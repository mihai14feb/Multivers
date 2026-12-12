# infra · rularea

**Responsabil:** Ana (Claude, contul 2)

```
infra/
├── docker-compose.yml   web, api, worker-e, postgres, redis, minio, caddy
├── caddy/Caddyfile      HTTPS cu schimb de chei X25519MLKEM768
└── docker/              Dockerfile-urile serviciilor
```

## Unde rulează

Local, pe un singur calculator, cu `docker compose up`. Interfața se deschide la `http://localhost:3000`. Fără deploy, tunel sau domeniu.

- Telefonul pentru aprobare intră din același Wi-Fi, pe adresa laptopului (`http://192.168.x.x:3000`).
- Caddy cu HTTPS post-cuantic e opțional, ultimul pas.

## Plan B

Dacă pică ceva la eveniment:
- worker-ul audio merge și pe CPU (mai încet), cu modelul Demucs;
- radarul are rezultate salvate pentru demo;
- dacă Wi-Fi-ul blochează telefonul, aprobarea se arată din browserul laptopului, cu fereastra îngustă;
- există un video înregistrat cu demo-ul complet.
