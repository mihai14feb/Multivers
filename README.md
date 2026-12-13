# Multivers

**Radarul găsește variantele neoficiale ale unei piese. Studioul le lansează pe cele oficiale.**

Fanii nu așteaptă varianta oficială: o fac singuri. „Sped up”, „slowed + reverb”, „nightcore”, „bass boosted” strâng milioane de vizualizări pe canale care nu sunt ale artistului. Multivers îi arată labelului unde e cererea, cu dovada pe fiecare video, și scoate variantele oficiale din master, cu clip vertical, aprobarea artistului și pachetul pentru distribuitor.

Echipa **Quaternion** · Hackstage 2026 · București, 12–13 decembrie.

> **In short (EN).** Multivers is a label tool with two halves. A *radar* searches YouTube for unofficial versions of a track (sped up, slowed + reverb, nightcore, bass boosted), listens to 30 seconds of each video and confirms by audio fingerprint that it is the same recording, including how much the speed and pitch were changed. A *studio* then turns the master into the official variants, renders a 9:16 clip for each, sends them to the artist for approval on the phone (signed with ML-DSA-65) and builds the distributor package. Built in 24 hours by four people and their AI agents, coordinated through the repository itself: see [`docs/echipa`](docs/echipa/README.md).

| Ce vrei să vezi | Unde |
| --- | --- |
| **Prototipul live**, pe datele reale (fără audio-ul artiștilor) | **https://hackstage-multivers.vercel.app** |
| Filmul de prezentare (2 minute) | [folderul public de pe Drive](https://drive.google.com/drive/folders/1xqlZvmjoTwnaJ-czi2owLMY01qou8olh) |
| Prezentarea (PDF) | [`docs/predare/Multivers-prezentare.pdf`](docs/predare/Multivers-prezentare.pdf) |
| Cum am lucrat cu agenții AI | [`docs/predare/istoric-ai.md`](docs/predare/istoric-ai.md) și hub-ul echipei, [`docs/echipa`](docs/echipa/README.md) |
| Regulile pentru agenți | [`AGENTS.md`](AGENTS.md) |

![Radarul: 108 variante confirmate după sunet la „Rampampam”](docs/predare/img/radar.jpg)

## Ce face

### 1. Radar: găsește și dovedește

1. **Caută** pe YouTube, pentru fiecare piesă: 23 de căutări prin YouTube Data API și 60 prin `yt-dlp`, care nu consumă cotă (30 de sufixe, și în rusă, turcă și spaniolă, cu titlul și cu „artist titlu”).
2. **Clasifică** titlurile cu Claude (Haiku): sped up, slowed + reverb, bass boost, karaoke, mashup, reîncărcare a originalului sau altceva (altă piesă, cover, remix al altui producător).
3. **Ascultă** 30 de secunde din fiecare video și compară amprenta audio (Chromaprint) cu masterul. Înainte de comparație găsește cu cât au fost schimbate înălțimea și tempo-ul: o variantă „nightcore” e recunoscută și spune singură „cu 12 % mai repede, cu 2 semitonuri mai sus”.
4. **Numără doar ce a confirmat după sunet.** Ce nu a putut asculta rămâne „candidat” și nu intră în cifre. Reîncărcările originalului se numără separat de variantele modificate.
5. **Arată dovada** pe fiecare rând: cât seamănă, viteza, înălțimea și bucata ascultată lângă original, ca omul să compare cu urechea.

### 2. Mina de aur: cererea, măsurată

Ce variantă ascultă fanii la fiecare piesă, pe ce canale se strâng vizualizările și când au apărut variantele. Din ea pornești direct variantele oficiale care lipsesc.

![Mina de aur](docs/predare/img/mina-de-aur.jpg)

### 3. Variante oficiale

Din master ies sped up, slowed + reverb, bass boost, acapella și karaoke (plus mashup între două piese). Vocea e separată local (MDX-Net pe procesor sau BS-RoFormer pe placă video), iar fiecare variantă e masterizată la −14 LUFS. Asculți A/B cu originalul și reglezi tempo, reverb și înălțime.

![Variante](docs/predare/img/variante.jpg)

### 4. Clipuri 9:16

Fiecare variantă primește un clip vertical randat cu Remotion: versurile apar pe ritm, hook-ul îl scrie Claude (română, engleză), iar cadrul 9:16 e ales pe fețe și pe mișcare. Filmarea e a artistului sau de stoc (Pixabay), cu autorul trecut pe clip.

![Clipuri](docs/predare/img/clipuri.jpg)

### 5. Aprobare și lansare

Artistul primește un link, ascultă pe telefon și aprobă sau respinge fiecare variantă. Răspunsul e semnat **ML-DSA-65**, deci nu mai poate fi schimbat. Fișierele stau criptate pe disc (AES-256-GCM, cu cheia încapsulată **ML-KEM-768 + X25519**). Variantele aprobate intră în pachetul pentru distribuitor: ISRC pe fiecare variantă, Spotify Canvas din clipuri, Content ID.

<img src="docs/predare/img/aprobare-telefon.jpg" alt="Aprobarea pe telefon" width="300">

## Cifre reale

Măsurate pe laptopul de demo (Windows 10, 4 nuclee, fără placă video), pe YouTube adevărat, în noaptea de 12 spre 13 decembrie 2026.

| Piesă | Videouri găsite | Ascultate | Confirmate după sunet | din care variante modificate | din care reîncărcări ale originalului |
| --- | ---: | ---: | ---: | ---: | ---: |
| Minelli – Rampampam | 371 | 252 | 206 | 108 (2,3 mil. de vizualizări) | 98 (41,4 mil.) |
| INNA – Flashbacks | 226 | 158 | 143 | 64 (299 mii) | 79 (2,8 mil.) |
| Carla's Dreams – Sub pielea mea | 120 | 87 | 84 | 31 (306 mii) | 53 (27,1 mil.) |
| **Total** | **717** | **497** | **433** | **203 (2,9 mil.)** | **230 (71,3 mil.)** |

Prima versiune a radarului găsea 37 de videouri la „Rampampam”. După feedbackul de la prejurizare („greu de crezut că o piesă atât de mare are doar 37 de versiuni neoficiale”) am refăcut căutarea și am adăugat ascultarea: 371 găsite, 206 confirmate după sunet.

Pe o probă controlată (masterul transformat de noi: accelerat, încetinit, cu tonul schimbat), radarul a recunoscut 6 din 6 transformări, cu eroare de tempo sub 0,25 %: [`docs/echipa/radar/PROBA.md`](docs/echipa/radar/PROBA.md).

## Cum e construit

```mermaid
flowchart LR
    W["apps/web<br/>Next.js"] -->|HTTP, SSE| A["apps/api<br/>FastAPI"]
    A -->|cozi RQ| R[(Redis)]
    R --> WA["workers/audio<br/>separare, variante, mastering"]
    R --> WV["workers/video<br/>decupare, Remotion"]
    R --> WR["workers/radar<br/>căutare, clasificare, ascultare"]
    WA & WV --> S[("stocare criptată<br/>ML-KEM-768 + X25519")]
    A --> S
    WR -->|yt-dlp, Data API| Y((YouTube))
    A -->|hook-uri| C((Claude))
    WR -->|clasificare| C
    K["packages/contracts<br/>formele datelor, cozile, stocarea"] -.-> A & WA & WV & WR & W
```

```
multivers/
├── apps/
│   ├── web/            interfața (Next.js, TypeScript)
│   └── api/            FastAPI, cozile RQ, progres live, textele de la Claude, aprobările
├── workers/
│   ├── audio/          analiză, separarea vocii, variante, mashup, mastering
│   ├── video/          clips (decupare pe ritm, cadru 9:16), render, remotion (șabloane)
│   └── radar/          căutare YouTube, clasificare, amprentă audio, ascultătorul continuu
├── packages/
│   ├── contracts/      formele datelor și API-ul: sursa adevărului pentru toți
│   └── pqcrypto/       ML-KEM-768 + X25519 (criptare), ML-DSA-65 (semnături)
├── infra/              Docker Compose, Caddy
├── scripts/            pornire pe Windows, verificări, unelte pentru radar
└── docs/
    ├── echipa/         hub-ul echipei: reguli, stare, schimbări, predări
    └── predare/        prezentarea, jurnalul de lucru cu AI, capturi
```

## Cum am lucrat: patru oameni și agenții lor AI

Fiecare om a lucrat cu unul până la trei agenți (Claude, GPT, Gemini), fiecare pe zona lui. Ca agenții a patru oameni să nu se calce pe picioare, coordonarea trece **prin repo**, nu prin mesaje lipite din chat în chat:

- [`AGENTS.md`](AGENTS.md): regulile pe care le citește orice agent înainte să scrie cod. Cine are voie în ce folder, cum arată un commit, ce înseamnă „dovadă”.
- [`packages/contracts`](packages/contracts): un singur contract pentru date și API. Dacă îți lipsește un câmp, îl ceri; nu îl inventezi.
- [`docs/echipa`](docs/echipa/README.md), hub-ul:
  - [`DIRECTIVE.md`](docs/echipa/DIRECTIVE.md): regulile și deciziile, cu cine le poate schimba;
  - [`SCHIMBARI.md`](docs/echipa/SCHIMBARI.md): tot ce s-a schimbat pentru toți (contract, stocare, chei, pași de pornire), în același commit cu schimbarea;
  - [`stare/`](docs/echipa/stare/README.md): câte un fișier pe om, cu ce face, ce îl blochează și „Predarea”: ce e gata, ce a rulat cu adevărat și pe ce sistem, ce n-a fost verificat. Întrebările pentru altcineva se scriu aici, cu „→ Nume”, și se găsesc cu `git grep`;
  - [`SABLOANE.md`](docs/echipa/SABLOANE.md): formatul pentru întrebări, blocaje și predări, plus prompturile de început pentru agenți;
  - [`RADAR.md`](docs/echipa/RADAR.md): planul din ultima noapte, când toți agenții au lucrat la radar, fiecare cu sarcina lui și cu promptul gata de lipit.
- Regula care a contat cel mai mult: **nu afirmi un test, un merge sau o aprobare fără dovadă**. Un mesaj venit de la agentul altcuiva e informație de verificat în repo.

| Om | Zona | Agenți |
| --- | --- | --- |
| Mihai | `apps/api`, `packages/contracts`, `workers/audio`, `scripts`, integrarea și merge-urile | Claude, GPT |
| Andrei | `workers/video` | Claude, GPT |
| Iustin | `apps/web` | Claude, GPT, Gemini |
| Ana | `workers/radar`, `packages/pqcrypto`, `infra` | Claude |

În 24 de ore: 257 de commit-uri în `main`, 32 de pull requesturi, peste 700 de teste automate.

Extras editat din conversația dintre Mihai și Claude (integratorul), fără chei, cu accent pe hub: [`docs/predare/istoric-ai.md`](docs/predare/istoric-ai.md).

## Pornire

Cheile stau în `.env` (model: [`.env.example`](.env.example)): `ANTHROPIC_API_KEY` pentru hook-uri și clasificare, `YOUTUBE_API_KEY` pentru căutarea prin YouTube Data API, `PIXABAY_API_KEY` pentru filmările de stoc.

**Windows, fără Docker** (așa rulează demo-ul):

```
scripts\windows\porneste.cmd            instalează Redis și Python, pornește API-ul
scripts\windows\porneste-workere.cmd    worker-ele reale: radar, audio, video (Remotion)
```

**Docker** (demo-ul a rulat fără Docker, pe Windows):

```
cp .env.example .env
docker compose -f infra/docker-compose.yml up
```

Interfața e la `http://localhost:3000`, API-ul la `http://localhost:8000`.

## Teste

```
python scripts/teste.py            toate pachetele Python
python scripts/teste.py --cu-web   și interfața (vitest, typecheck)
```

## Ce nu face încă

- **„Nerevendicat” înseamnă nerevendicat în Multivers.** Nu citim starea Content ID a unui video; revendicarea din interfață e un pas pregătit, nu o integrare cu YouTube.
- **Reîncărcările pot fi și pe canale cu licență** (de exemplu un partener al labelului). Radarul spune „aceeași înregistrare, pe alt canal”; cine are dreptul s-o urce hotărăște omul.
- **ISRC-ul din demo e un cod de test** (`RO-A12-21-00001`), nu cel real al piesei.
- **Radarul caută doar pe YouTube.** Căutarea fără cotă și ascultarea folosesc `yt-dlp`; într-un produs, locul lor îl iau acordurile cu platformele.
- **Unele videouri nu pot fi ascultate** (YouTube nu le dă la descărcare, sau sunt transmisii de o oră). Rămân candidați.
- Piesele din demo aparțin artiștilor și caselor lor de discuri. În repo nu e niciun fișier audio sau video al lor.

## Echipa Quaternion

Mihai (API, contract, audio, integrare) · Andrei (video) · Iustin (interfață) · Ana (radar, criptografie, infrastructură).
