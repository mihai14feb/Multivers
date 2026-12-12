# Iustin · interfața

## Proiectul pe scurt

Multivers face variantele oficiale ale unei piese: sped up, slowed + reverb, bass boost, acapella, karaoke și mashup. Pentru fiecare variantă generează un clip UGC 9:16, cu hook scris de Claude. Un radar găsește pe YouTube variantele neoficiale, ca să fie revendicate prin Content ID. Artistul aprobă totul de pe telefon. Suntem echipa Quaternion la Hackstage 2026 (12–13 decembrie, București). **Interfața e ce vede juriul, deci trebuie să arate exact ca în design.**

## Echipa

| Om | Zona |
| --- | --- |
| Mihai | api, contract, audio, integrare, pitch |
| Andrei | video |
| Iustin | `apps/web` |
| Ana | radar, criptografie, infra |

## Design-ul

- **Ecranele:** canvas-ul „Multivers – ecranele aplicației”, pagina Neon (11 ecrane). Fă screenshot-uri din el pentru agenți.
- **Design system-ul:** „Multivers · Neon”. Tokenurile (culori, spațiere, raze) și CSS-ul componentelor le iei de acolo, în `apps/web/styles`. Linkurile ți le dă Mihai.
- **Fontul:** Geist pentru tot, Geist Mono doar pentru cifre (timp, BPM, LUFS, ISRC). Cu `next/font`.
- **Culorile:**
  - fundal `#060607`, suprafețe `#0E0F11` și `#16181B`, linii `#24272B` și `#5F646B`;
  - text `#EDEDEB` și `#8F949B`;
  - accent `#2BFF88`, folosit doar pentru acțiunea principală, focus și „aprobat”;
  - eroare `#FF5A4F`.
- **Regulile:**
  - un singur buton verde pe ecran;
  - butoanele de același rang au aceeași mărime (40 px înălțime, minimum 148 px lățime);
  - icoanele sunt Lucide, cu contur 1,75;
  - fără emoji.

## Agenții lui Iustin

### Claude 20$: scheletul și componentele (întâi el)
**Branch:** `iustin/web`. **Lucrează în:** `apps/web`, doar `app/layout`, `components/ui`, `styles`, `lib`.

1. Next.js (App Router, TypeScript strict, Tailwind), cu tokenurile ca variabile CSS și tema Tailwind din ele.
2. Layout-ul: meniul din stânga (Piese, Mina de aur, Radar, Lansări, Mashup, Setări), avatarul jos.
3. `components/ui`: Button (primary, secondary, ghost, danger, sm, icon), Badge, Tabs, Field (input, select, slider, switch), Table, Player (wavesurfer.js, cu A/B), VariantPicker, ClipPreview 9:16 cu zone sigure, Toast.
4. `lib/api.ts`, după tipurile din `packages/contracts/generated`, și `lib/mocks.ts` din `packages/contracts/mocks`.

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/iustin.md și apps/web/README.md. Ești agentul Claude al lui Iustin și scrii doar în apps/web (layout, components/ui, styles, lib). Fă scheletul Next.js cu App Router și TypeScript strict, tokenurile de culoare din docs/echipa/iustin.md ca variabile CSS, layout-ul cu meniul din stânga și componenta Button. Arată-mi butonul înainte să faci restul.
```

### GPT: ecranele piesei
**Lucrează în:** `apps/web/app/piese/[id]/…`, după ce există `components/ui`.

Ecranele:
- Variante (grila de 6, playerul cu A/B, sliderele pentru tempo, reverb și înălțime, starea aprobării);
- Clipuri (grila 9:16, editarea hook-ului RO/EN, cele 4 șabloane, comutatorul pentru zonele sigure);
- Lansare (tabelul cu ISRC, Content ID, lista de verificat).

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/iustin.md și apps/web/README.md. Ești agentul GPT al lui Iustin și scrii doar în apps/web/app/piese/[id]. Folosește numai componentele din apps/web/components/ui și datele din lib/mocks.ts. Fă ecranul Variante după screenshot-ul atașat.
```

### Gemini: restul ecranelor
**Lucrează în:**
- `apps/web/app/piese` (catalogul) și `piese/noua` (încărcarea);
- `mina-de-aur`, `radar`, `mashup`, `setari`;
- `aprobare/[token]` (pe telefon, fără meniul din stânga).

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/iustin.md și apps/web/README.md. Ești agentul Gemini al lui Iustin și scrii doar în rutele care îți sunt date în docs/echipa/iustin.md. Folosește numai componentele din apps/web/components/ui și datele din lib/mocks.ts. Fă ecranul din screenshot-ul atașat, cât mai fidel.
```

## Ordinea și ce înseamnă gata

1. **Pentru demo, pe datele de test:** Încarcă piesă → Variante (cu progresul live) → Clipuri → Aprobare pe telefon → Radar.
2. **Legarea la API-ul real,** când îl anunță Mihai. Progresul vine prin SSE de la `/jobs/{id}/events`.
3. Mina de aur, Mashup, Setări, Lansare.

**Toate textele în română cu diacritice, cum sunt în design.** Nu inventa câmpuri: dacă îți lipsește ceva, îi spui lui Mihai.
