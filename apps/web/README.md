# apps/web · interfața

**Responsabil:** Iustin · Next.js (App Router) + TypeScript + Tailwind + shadcn/ui + wavesurfer.js

Referința vizuală: canvas-ul „Multivers – ecranele aplicației” (paginile Neon și Lime) și design system-ul Multivers.

## Cine face ce

| AI | Ce face |
| --- | --- |
| Claude 20$ | Întâi: scheletul (layout, meniul din stânga), stilurile din design system în `styles/`, componentele comune din `components/ui/` (butoane, insigne, tabel, player, câmpuri) |
| GPT | `piese/[id]/variante`, `piese/[id]/clipuri`, `piese/[id]/lansare` |
| Gemini | `piese`, `piese/noua`, `mina-de-aur`, `radar`, `mashup`, `setari`, `aprobare/[token]` |

GPT și Gemini folosesc doar componentele din `components/ui/`. Nu își fac butoane sau culori proprii.

## Rute

| Rută | Ecran |
| --- | --- |
| `/piese` | Catalogul de piese |
| `/piese/noua` | Încarcă piesă |
| `/piese/[id]/variante` | Variante, player, reglaje |
| `/piese/[id]/clipuri` | Clipuri 9:16, hook, zone sigure |
| `/piese/[id]/lansare` | Pachetul pentru distribuitor |
| `/mina-de-aur` | Piese cu cerere neoficială mare |
| `/radar` | Variante neoficiale de pe YouTube |
| `/mashup` | Două piese aliniate |
| `/setari` | Echipă, conexiuni, securitate |
| `/aprobare/[token]` | Pagina de pe telefon a artistului, fără login |

## Structură

```
apps/web/
├── app/            rutele de mai sus
├── components/
│   ├── ui/         componentele comune (Claude)
│   └── …           componente pe ecran
├── lib/
│   ├── api.ts      clientul API, după packages/contracts
│   └── mocks.ts    datele de test, până merge API-ul
└── styles/         tokenurile și CSS-ul din design system
```

## Ordinea

1. Ecranele pe datele de test din `packages/contracts/mocks`.
2. Progresul job-urilor din SSE (`/jobs/{id}/events`).
3. Legarea la API-ul real, când îl anunță Mihai.
