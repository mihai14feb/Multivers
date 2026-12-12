# workers/video · clipurile UGC

**Responsabil:** Andrei · Remotion + ffmpeg, pe CPU (fără CUDA)

| Folder | AI | Ce face |
| --- | --- | --- |
| `remotion/` | Claude 200$ | Cele 4 șabloane 9:16 (Hook mare, Versuri pe ecran, Înainte / după, Reacție), textul hook-ului, zonele sigure TikTok/Reels |
| `render/` | Claude 20$ | Worker-ul din coada `video`: randare, export Spotify Canvas, arhiva ZIP a pachetului de lansare |
| `clips/` | GPT | Alege cele mai bune 15 secunde pe ritm, taie clipul artistului, rezerva Pexels cu licența salvată |

**Primește:** varianta (audio), clipul artistului sau unul Pexels, hook_text, caption_cta, template_style.
**Trimite:** MP4 1080 × 1920 și miniatura în stocare (`put_bytes` din `multivers_contracts.storage`), plus fișa clipului (sursă, licență).

Hook-ul stă mereu în zona sigură: sub primele 9 % din înălțime, deasupra ultimelor 24 % și la stânga coloanei de butoane.
