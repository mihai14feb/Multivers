# infra · rularea

**Responsabil:** Ana (Claude, contul 2)

```
infra/
├── docker-compose.yml   web, api, worker-e, postgres, redis, minio, caddy
├── caddy/Caddyfile      HTTPS cu schimb de chei X25519MLKEM768
└── docker/              Dockerfile-urile serviciilor
```

## Plan B

Dacă pică ceva la eveniment:
- worker-ul audio merge și pe CPU (mai încet), cu modelul Demucs;
- radarul are rezultate salvate pentru demo;
- există un video înregistrat cu demo-ul complet.
