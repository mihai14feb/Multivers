# workers/video/remotion

**Andrei · Claude 200$**

Șabloanele Remotion, 1080 × 1920, 30 fps, H.264 + AAC.

```
remotion/
├── src/
│   ├── Root.tsx               compozițiile: HookMare și HookMare-Zone (cu zonele sigure desenate)
│   ├── props.ts               props comune: audioUrl, videoUrl, hookText, caption, durationSec, lang
│   ├── safe-zones.ts          zonele interzise și zonele pentru hook / caption, în pixeli
│   ├── theme.ts               culori, font, dimensiuni (singurul loc cu valori vizuale)
│   ├── templates/             HookMare (gata); urmează VersuriPeEcran, InainteDupa, Reactie
│   ├── components/            HookText, Caption, SafeZonesOverlay
│   └── lib/                   first-beat (primul beat din audio), fit-text (mărimea textului)
├── tests/                     vitest: zonele sigure, primul beat, potrivirea textului
├── scripts/make-test-media.sh material sintetic în data/test (ignorat de git)
└── demo-props.json            datele clipului clp_noapte_1 din packages/contracts/mocks
```

## Comenzi

```bash
npm install
npm run media:test     # face data/test/clip_artist_test.mp4 și noapte_slowed_test.wav
npm run studio         # previzualizare în browser
npm run render:demo    # out/hook-mare.mp4
npm run render:zone    # același clip, cu zonele sigure desenate
npm test && npm run typecheck
python3 scripts/check-flicker.py out/hook-mare.mp4   # verifică fiecare cadru: hook-ul și caption-ul nu dispar
```

Randarea pentru un clip real (o face worker-ul din `render/`):

```bash
npx remotion render src/index.ts HookMare out/clip.mp4 --props='{"audioUrl":"https://…","videoUrl":"https://…","hookText":"…","caption":"…","durationSec":15,"lang":"ro"}'
```

## Cum funcționează „Hook mare”

- **Video:** clipul artistului, tăiat centrat pe 9:16, fără sunet.
- **Audio:** varianta, primită deja tăiată pe secvența aleasă (`audioUrl` pornește la `clip.start_sec`).
- **Hook:** text alb-cald pe casete închise, câte una pe rând, în TikTok Sans. Mărimea se alege automat (112 → 60 px), pe cel mult 4 rânduri, ca orice hook de până la 60 de caractere să încapă în zona sigură.
- **Pop pe beat:** textul apare pe primul beat găsit în audio (căutat în prima secundă): 70 % → 110 % în 0,1 s, apoi 100 % la 0,3 s.
- **Caption:** `clip.caption_cta`, jos în stânga, pe tot clipul, intră imediat după pop-ul hook-ului. Se împarte la „·”: mesajul gras, îndemnul mai mic. În stânga, patru bare chihlimbarii urmăresc muzica reală (bas, corp, voce, strălucire).
- **Hook-ul vine din contract** ca `clip.hooks: [{lang, text}]`; worker-ul alege textul după `lang` și îl trimite în `hookText`.

## Biblioteci

| Bibliotecă | De ce |
| --- | --- |
| `remotion`, `@remotion/cli` | randarea compozițiilor React în MP4 |
| `@remotion/bundler`, `@remotion/renderer` | le folosește worker-ul din `render/` (node/render.mjs), ca să raporteze progresul exact |
| `@remotion/media-utils` | citește audio-ul, ca hook-ul să pornească pe primul beat |
| `@remotion/layout-utils` | măsoară textul în browser, ca hook-ul să încapă în zona sigură |
| `@fontsource/tiktok-sans` | fontul oficial TikTok (licență OFL), cu ș și ț corecte; aspect nativ |
| `vitest` | testele pentru funcțiile care calculează |

Versiunile pachetelor `remotion` și `@remotion/*` sunt fixate la aceeași valoare; schimbă-le doar împreună.

## Notă pentru mașinile fără Chrome descărcat de Remotion

Remotion își descarcă singur browserul la prima randare. Dacă rețeaua nu permite, folosește Chrome-ul instalat:

```bash
--browser-executable=/usr/bin/google-chrome --chrome-mode=chrome-for-testing
```
