# Andrei · motorul video

## Proiectul pe scurt

Multivers face variantele oficiale ale unei piese: sped up, slowed + reverb, bass boost, acapella, karaoke și mashup. Pentru fiecare variantă generează un clip UGC 9:16, cu hook scris de Claude. Un radar găsește pe YouTube variantele neoficiale, ca să fie revendicate prin Content ID. Artistul aprobă totul de pe telefon. Suntem echipa Quaternion la Hackstage 2026 (12–13 decembrie, București). **Clipurile generate automat sunt jackpot-ul temei „Automated content for artists”, deci partea ta e cea mai vizibilă în demo.**

## Echipa

| Om | Zona |
| --- | --- |
| Mihai | api, contract, audio, integrare, pitch |
| Andrei | `workers/video` |
| Iustin | `apps/web` |
| Ana | radar, criptografie, infra |

## Cum arată un clip bun

- **Format:** 1080 × 1920, 30 fps, 15 secunde, H.264 + AAC.
- **Imaginea:** în stil UGC, adică arată filmat cu telefonul, nu ca o reclamă. Sursa principală e clipul artistului, iar Pexels doar ca rezervă, cu licența salvată.
- **Hook-ul:** text mare, alb-cald pe casete închise, în stilul nativ TikTok. Vine de la Claude, prin API, în `clip.hooks` (câte un text pe limbă: `[{lang, text}]`), `caption_cta` și `template_style`.
- **Zonele sigure:** nimic important în primele 9 % de sus, în ultimele 24 % de jos și în coloana de butoane din dreapta (15 % din lățime, între 40 % și 74 % din înălțime).
- **Sunetul:** varianta oficială, pe cele mai bune 15 secunde (refrenul sau drop-ul).

## Agenții lui Andrei

### Claude 200$: șabloanele Remotion
**Branch:** `andrei/remotion`. **Lucrează în:** `workers/video/remotion`.

1. Proiectul Remotion, cu compoziția 9:16 și props comune: `audioUrl`, `videoUrl`, `hookText`, `caption`, `durationSec`, `lang`.
2. `safe-zones.ts`, plus un mod de previzualizare care desenează zonele.
3. Șabloanele, în ordinea asta: **Hook mare** (primul, e cel din demo), apoi Versuri pe ecran, Înainte / după, Reacție.
4. Textul hook-ului: animat la intrare, sincron cu primul beat. Încape în zona sigură la orice lungime de până la 60 de caractere.

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/andrei.md și workers/video/README.md. Ești agentul Claude al lui Andrei și scrii doar în workers/video/remotion. Fă proiectul Remotion în TypeScript strict, compoziția 1080×1920 la 30 fps și șablonul „Hook mare”, cu zonele sigure din docs/echipa/andrei.md. Props: audioUrl, videoUrl, hookText, caption, durationSec, lang.
```

### Claude 20$: worker-ul de randare
**Branch:** `andrei/render`. **Lucrează în:** `workers/video/render`.

1. Pachetul Python `multivers_render`, cu funcția `multivers_render.worker.render_clip(job_id, payload)` pentru coada `video`.
   - Payload-ul e `ClipJob`, adică track, variantă și clip.
   - Citește varianta cu `get_bytes` și rulează randarea Remotion.
   - Urcă MP4-ul la `clip.video_key` și miniatura la `clip.thumb_key`, cu `put_bytes`.
   - Raportează cu `report()`, iar la final trimite `JobResult(kind="clip", data=clip actualizat)`.
   - Exemplul complet e în `docs/echipa/README.md`, „Cum scrie un worker”.
2. Exportul pentru Spotify Canvas: 3–8 secunde, vertical, fără text.
3. Arhiva ZIP a pachetului de lansare, prin `multivers_render.worker.export_release(job_id, payload)`. Payload-ul e `ReleaseExportJob`.
   - **Ce pui în ZIP:** variantele, clipurile, `manifest.json` = `manifest_bytes(release)` din contract și `manifest.sig` = `release.manifest_signature`.
   - **Rezultatul:** îl urci la `release.package_key`.

**Folosește Sonnet și sesiuni scurte. E cont de 20$.**

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/andrei.md și workers/video/render/README.md. Ești agentul Claude al lui Andrei și scrii doar în workers/video/render. Fă worker-ul RQ pentru coada „video”: primește un clip după contractul din packages/contracts, rulează randarea Remotion, salvează rezultatul cu put_bytes din multivers_contracts.storage la tracks/{track_id}/clips/{clip_id}.mp4 și scrie progresul în Redis (job:{job_id}).
```

### GPT: tăierea clipurilor
**Branch:** `andrei/clips`. **Lucrează în:** `workers/video/clips`.

1. Alegerea celor mai bune 15 secunde din variantă: energia, refrenul, pornirea pe un beat.
2. Tăierea clipului artistului pe acea durată, cu ffmpeg, în 9:16 (crop centrat pe subiect, dacă se poate).
3. Rezerva Pexels: căutare după starea piesei, descărcare, cu licența și autorul salvate în fișa clipului.

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/andrei.md și workers/video/clips/README.md. Ești agentul GPT al lui Andrei și scrii doar în workers/video/clips. Scrie în Python 3.12 o funcție care alege cele mai bune 15 secunde dintr-un WAV (librosa: energie și beat-uri) și una care taie un video la 9:16 pe acel interval, cu ffmpeg. Fiecare cu testul ei.
```

## Ordinea și ce înseamnă gata

1. **Pentru demo:** un clip „Hook mare” randat din varianta slowed + reverb, cu hook-ul venit de la API. Trebuie să meargă până sâmbătă seara.
2. Celelalte trei șabloane.
3. Spotify Canvas și pachetul ZIP.

## Primești și trimiți

- **Primești de la Mihai:** varianta audio din stocare (`get_bytes`) și câmpurile `hooks`, `caption_cta`, `template_style` ale clipului.
- **Trimiți:** MP4-ul și miniatura în stocare (`put_bytes`), starea clipului după contract. Iustin le afișează în ecranul Clipuri.
