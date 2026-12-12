# Mihai · backend, audio, contract, integrare, pitch

## Proiectul pe scurt

Multivers face variantele oficiale ale unei piese: sped up, slowed + reverb, bass boost, acapella, karaoke și mashup. Pentru fiecare variantă generează un clip UGC 9:16, cu hook scris de Claude. Un radar găsește pe YouTube variantele neoficiale, ca să fie revendicate prin Content ID. Artistul aprobă totul de pe telefon, cu semnătură post-cuantică. Suntem echipa Quaternion la Hackstage 2026 (12–13 decembrie, București), iar codul se scrie doar la eveniment.

## Echipa

| Om | Zona |
| --- | --- |
| Mihai | `apps/api`, `packages/contracts`, `workers/audio`, `scripts`, merge-urile, pitch-ul |
| Andrei | `workers/video` (Remotion, randare, clipuri) |
| Iustin | `apps/web` (Next.js) |
| Ana | `workers/radar`, `packages/pqcrypto`, `infra` |

## Agenții lui Mihai

### Claude: api și contract
**Branch:** `mihai/api`. **Lucrează în:** `packages/contracts`, `apps/api`, `scripts`.

Sarcinile, în ordine:
1. **Contractul (prima oră, blochează pe toți):** modelele Pydantic în `packages/contracts/multivers_contracts` pentru Track, Variant, Clip, Job, Approval, RadarVideo, Release. Apoi JSON Schema, OpenAPI și tipurile TypeScript în `generated/`. Plus date de test realiste în `mocks/`, pentru piesa „Noapte pe A2” de Artist Demo.
2. **API-ul FastAPI:** încărcarea masterului în stocare (`data/obiecte`), pornirea job-urilor în cozi, progresul prin SSE din Redis (`job:{id}`, canalul `jobs:{id}`), catalogul.
3. **`services/claude.py`:** cu `claude-sonnet-5-5` și răspuns JSON pe schemă, produce `hooks` (câte unul pe limbă: RO/EN/ES), `caption_cta` și `template_style`.
4. **Aprobările:** linkul cu token, răspunsul artistului semnat ML-DSA prin `packages/pqcrypto`.
5. **`scripts/seed_demo.py`:** datele pentru demo.

**Gata înseamnă:** interfața poate porni un job și îi vede progresul live.

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/mihai.md, packages/contracts/README.md și apps/api/README.md. Ești agentul Claude al lui Mihai și scrii doar în packages/contracts, apps/api și scripts. Începe cu contractul: modelele Pydantic, JSON Schema, OpenAPI, tipurile TypeScript și datele de test pentru „Noapte pe A2”. Arată-mi modelele înainte să treci la API.
```

### GPT (Codex): audio
**Branch:** `mihai/audio`. **Lucrează în:** `workers/audio`.

Sarcinile, în ordine:
1. `analyze.py`: tempo, tonalitate, durată (librosa sau Essentia).
2. `separate.py`: voce și instrumental cu audio-separator (BS-RoFormer pe GPU, Demucs pe CPU ca rezervă).
3. `variants.py`: sped up (+20 %), slowed + reverb (−18 %, mix 35 %), bass boost (+6 dB sub 120 Hz), acapella. Cu Rubber Band, pedalboard și ffmpeg.
4. `master.py`: normalizare la −14 LUFS cu pyloudnorm, limitare la −1 dBTP.
5. `worker.py`: funcțiile `analyze`, `separate`, `render_variant` și `render_mashup`, cu semnătura `(job_id, payload)`.
   - Payload-urile sunt `AnalyzeJob`, `SeparateJob`, `VariantJob`, `MashupJob`.
   - Raportarea se face cu `report()` din contract.
   - Fișierele se citesc și se scriu doar cu `get_bytes` și `put_bytes`.
   - Tabelul complet e în `docs/echipa/README.md`, „Cum scrie un worker”.
6. Abia după demo: karaoke (versuri cu WhisperX) și mashup.

**Gata înseamnă:** din `master.wav` ies trei variante masterizate, cu teste care verifică durata și LUFS-ul.

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/mihai.md și workers/audio/README.md. Ești agentul GPT al lui Mihai și scrii doar în workers/audio. Scrie funcții pure în Python 3.12, fiecare cu testul ei în tests/. Începe cu analyze.py și variants.py (sped up, slowed + reverb), pe un fișier WAV de test generat în teste.
```

## Ce mai face Mihai, fără agent

- Merge în `main` cam la 2 ore. Primul drum demo cap-coadă trebuie să meargă până sâmbătă seara.
- Auditul de securitate cu Mythos pe api, pqcrypto și infra, duminică dimineața.
- Pitch-ul și video-ul de rezervă cu demo-ul.
