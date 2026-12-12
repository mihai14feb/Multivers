# workers/video/remotion

**Andrei · Claude 200$**

Șabloanele Remotion, 1080 × 1920, 30 fps, H.264 + AAC.

```
remotion/
├── src/
│   ├── Root.tsx               compozițiile: HookMare, VersuriPeEcran, InainteDupa, Reactie și perechile lor „-Zone”
│   ├── props.ts               props comune: audioUrl, videoUrl, hookText, caption, durationSec, lang (+ opționale pe șablon)
│   ├── safe-zones.ts          zonele interzise și zonele pentru hook / caption, în pixeli
│   ├── theme.ts               culori, font, dimensiuni (singurul loc cu valori vizuale)
│   ├── templates/             HookMare, VersuriPeEcran, InainteDupa, Reactie
│   ├── components/            HookText, WordsText, Caption, Tag, Footage, SafeZonesOverlay
│   └── lib/                   first-beat, fit-text, word-times (când apare fiecare cuvânt), use-clip-audio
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

## Celelalte șabloane

| Șablon | Ce se vede | Props în plus |
| --- | --- | --- |
| **Versuri pe ecran** | Hook-ul apare cuvânt cu cuvânt, câte unul pe beat. Cuvântul curent e alb, cele spuse rămân stinse; la final se aprind toate. Dacă nu încap în primele 60 % din clip, pasul se înjumătățește. | `beats` (secunde); fără ele, pornește de la primul beat găsit |
| **Înainte / după** | Întâi originalul: filmarea stinsă și eticheta mare „original”. La `splitSec`, o lumină scurtă, apoi varianta: hook-ul sare, iar deasupra caption-ului apare numele variantei. | `beforeAudioUrl`, `splitSec`, `beforeLabel`, `afterLabel`; fără ele iese ca „Hook mare” |
| **(toate)** | La filmarea de stoc, un rând mic sub caption cu autorul („video: Autor / Pixabay”), în zona sigură. | `credit` |
| **Reacție** | Filmarea într-un cadru rotunjit, sus; dedesubt hook-ul, aliniat la stânga, ca replica cuiva care ascultă. | niciunul |

Previzualizare cu zonele desenate: `npx remotion still src/index.ts Reactie-Zone out/reactie.jpg --props=./demo-props.json --public-dir=data/test --frame=200`.

`scripts/check-flicker.py` e făcut pentru „Hook mare” (caută hook-ul în zona de sus, de la cadrul 45); pentru celelalte șabloane verificarea se face pe cadre extrase.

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
