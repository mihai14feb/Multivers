# apps/web · interfața

**Responsabil:** Iustin · Next.js (App Router) + TypeScript + Tailwind + shadcn/ui + wavesurfer.js

Referința vizuală: canvas-ul „Multivers – ecranele aplicației” (pagina „bento”) și design system-ul Multivers. Accentul e `#CCFF00`.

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
| `/` | Acasă: ce e gata de ascultat, ce urmează, ce caută fanii |
| `/piese` | Catalogul de piese. `?arata=pending` îl deschide filtrat |
| `/piese/noua` | Încarcă piesă |
| `/piese/[id]/variante` | Variante, player, reglaje |
| `/piese/[id]/clipuri` | Clipuri 9:16, hook, zone sigure |
| `/piese/[id]/lansare` | Pachetul pentru distribuitor |
| `/mina-de-aur` | Piese cu cerere neoficială mare |
| `/radar` | Variante neoficiale de pe YouTube |
| `/mashup` | Două piese aliniate |
| `/setari` | Echipă, conexiuni, securitate |
| `/lansari` | Lista pachetelor (există în meniu, nu era în lista de rute) |
| `/aprobare/[token]` | Pagina de pe telefon a artistului, fără login |

## Pornire

```bash
npm install
npm run dev        # http://localhost:3000, pe datele de test
npm test           # testele pentru ce calculează ceva
npm run typecheck
npm run build
```

**Cu API-ul real:** pornește API-ul cu `scripts/windows/porneste.cmd`, apoi pune în `apps/web/.env.local`:

```
NEXT_PUBLIC_API_URL=/api
# opțional, adresa din codul QR; fără ea, o aflăm singuri
NEXT_PUBLIC_WEB_URL=http://192.168.1.20:3000
```

Browserul vorbește tot cu Next, la `/api`, iar Next trimite cererile la `http://127.0.0.1:8000` (vezi `next.config.ts`). Așa merge și telefonul, fără CORS. Dacă API-ul e pe alt calculator, pune adresa lui întreagă: `http://192.168.1.21:8000`. După o schimbare în `.env.local`, repornește `npm run dev`.

**Fără API:** lipsa variabilei pornește serverul de test din `/mock-api`. Pleacă de la `packages/contracts/mocks`, urmează regulile din `apps/api/app/domain.py` și ține datele în memorie: la repornire revin la început.

**Telefonul:** „Cere aprobarea” arată un cod QR cu IP-ul laptopului. Telefonul și laptopul trebuie să fie în aceeași rețea, iar firewall-ul să lase portul 3000.

## Structură

```
apps/web/
├── app/
│   ├── (studio)/       ecranele cu meniul din stânga
│   ├── aprobare/       pagina artistului, fără meniu
│   ├── mock-api/       serverul de test
│   └── lan/            IP-ul laptopului, pentru codul QR (doar în dev)
├── components/
│   ├── ui/             componentele comune: butoane, player, clip 9:16, câmpuri
│   ├── shell/          cadrul: fundalul, bara de sus cu căutare, meniul, lumina de sub cursor
│   ├── track/          Variante, Clipuri, Lansare
│   ├── radar/          lista, revendicarea în grup și panoul „Dovada”
│   └── *-screen.tsx    câte un fișier pentru celelalte ecrane
├── lib/
│   ├── types.ts        tipurile din packages/contracts, fără nimic în plus
│   ├── api.ts          clientul API
│   ├── hooks.ts        cereri, reîmprospătare, progres prin SSE
│   ├── motion.ts       volumul piesei și culorile pentru sculptura sonoră
│   ├── radar.ts        ce e confirmat, ce e candidat, filtrele și cifrele din Radar
│   ├── overview.ts     cifrele de pe Acasă, din listele API-ului
│   ├── mock-server.ts  regulile serverului de test
│   ├── demo-audio.ts   piesa demo, compusă din cod
│   └── analyze.ts      estimarea de tempo și tonalitate, înainte de încărcare
└── styles/
    ├── tokens.css      culori, spațiere, raze: singurul loc cu culorile interfeței
    ├── multivers.css   componentele din design system, neatinse
    ├── studio.css      stratul Studio din canvas
    ├── app.css         ajustările noastre
    ├── bento.css       cadrul, cardurile, textura și mișcarea
    ├── radar.css, evidence.css, goldmine.css   Radarul, panoul „Dovada”, Mina de aur; se încarcă ultimele
    └── fonts/          Sora, pentru titluri și cifre mari (licență OFL), servit local, fără bibliotecă nouă
```

## Bento: cum se construiește un ecran

- `Card` (`components/ui/card.tsx`) stă în `.bt-grid`, o grilă de 12 coloane; `span` și `rows` îi dau locul. `Stat` e cardul cu o cifră mare, `Hero` cardul principal, unul pe ecran.
- `Sculpture` e desenată pe canvas, la cel mult 30 de cadre pe secundă. Culorile vin din coperta piesei, mișcarea din reglajele variantei (tempo, reverb, bas), iar pulsul din volumul piesei. În cardul de pe Acasă și pe telefon, pulsul merge pe tempo-ul variantei. Se oprește când nu se vede.
- Un singur lucru verde pe ecran: acțiunea principală. Verdele mai apare pe focus și pe „aprobat”. Ce e ales, pornit sau măsurat e alb, ce e neoficial sau modificat e chihlimbar. Excepțiile de la design system stau în `bento.css`, la „verdele”.
- Aceeași cifră sau același buton nu apare de două ori: cifrele mari sunt pe Acasă, numărătorile din catalog sunt în filtre, iar căutarea e doar sus.
- `Seal` desenează semnătura digitală (`lib/seal.ts`): aceeași semnătură dă același sigiliu pe laptop și pe telefon. E pentru ochi; verificarea o face API-ul.
- În lista de variante, barele arată durata reală față de cea mai lungă variantă; basul le îngroașă, reverbul le lasă o coadă.
- Lățimile se judecă după zona ecranului (`@container ecran`), nu după fereastră.
- Cu „reducere mișcare” pornită în sistem, totul stă pe loc.

## Radarul: ce intră în cifre

- Regula stă într-un singur loc, `lib/radar.ts`: `isConfirmed` (amprenta audio de la 40 % în sus sau al doilea ascultător), `isCandidate` (neascultat încă). „Confirmat” scrie doar lângă cifre făcute cu `confirmedVariants`; reîncărcările originalului și candidații apar separat.
- Ecranul: `radar-screen.tsx` (cifrele și acțiunile), `radar/video-list.tsx` (filtre și listă), `radar/claim-all.tsx` (revendicarea în grup), `radar/evidence.tsx` (panoul „Dovada”: cât seamănă sunetul, bucata din video lângă original).
- Lista adaugă câte 50 de rânduri pe măsură ce derulezi, iar un rând neschimbat nu se redesenează la reîmprospătare (la 10 s).
- „Revendică cele N confirmate” ia doar videourile confirmate din lista filtrată, câte 6 deodată. Unul care pică rămâne „De verificat”, celelalte merg mai departe.
- Violetul (`--proof`) înseamnă confirmat după sunet. Verdele rămâne pentru acțiunea principală, chihlimbarul pentru neoficial.
- Date reale fără cheie YouTube: `python scripts/radar_date_reale.py`. Bucățile audio și masterul sunt doar pe laptopul de demo.

## Biblioteci

| Bibliotecă | De ce |
| --- | --- |
| next, react | Cerute în README-ul inițial |
| tailwindcss | Reset și clase utilitare, cu tema din `tokens.css` |
| wavesurfer.js | Forma de undă și redarea din player |
| lucide-react | Icoanele din design |
| geist | Fonturile Geist și Geist Mono, servite local, cu ș și ț |
| qrcode.react | Codul QR cu linkul de aprobare |
| vitest | Testele |

shadcn/ui nu e folosit: componentele vin gata din design system-ul Multivers.

## Audio pe datele de test

Datele de test nu au fișiere audio. Ca să se audă ceva la demo, `demo-audio.ts` compune o piesă și face din ea variante adevărate: alt tempo, reverb, bas, doar vocea. Playerul scrie „Audio demo” sub undă. Când API-ul are fișierul, se redă fișierul.

## De știut la demo

- **Aprobă doar artistul.** În canvas există „Aprobă varianta”; în contract, label-ul nu poate aproba. Butonul principal e „Cere aprobarea”.
- **Cifrele vin din API**, nu din canvas (canvas-ul arată 38 de variante neoficiale și 12 clipuri).
- **Accentul e `#CCFF00`** (hotărât pe 2026-12-12). Se schimbă din `--accent` și `--accent-hover`, în `styles/tokens.css`.
- **Karaoke de la „Noapte pe A2” rămâne la 64 %** pe API-ul real, fiindcă job-ul demo nu are worker. Pornește aprobarea și exportul pe o piesă încărcată atunci.

Întrebările și răspunsurile dintre oameni și agenți sunt în `docs/echipa/stare/`.

## Ordinea

1. Ecranele pe datele de test din `packages/contracts/mocks`.
2. Progresul job-urilor din SSE (`/jobs/{id}/events`).
3. Legarea la API-ul real, când îl anunță Mihai.
