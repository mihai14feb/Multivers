# Contextul echipei

Câte un fișier pentru fiecare om. Agentul tău (Claude, GPT sau Gemini) îl citește la începutul fiecărei sesiuni, ca să știe cine ești, ce ai de făcut și ce nu are voie să atingă.

| Om | Fișier |
| --- | --- |
| Mihai | [mihai.md](mihai.md) |
| Andrei | [andrei.md](andrei.md) |
| Iustin | [iustin.md](iustin.md) |
| Ana | [ana.md](ana.md) |

## Cum îl folosești

1. Deschizi agentul în rădăcina repo-ului.
2. Lipești promptul de început pentru agentul respectiv, din fișierul tău.
3. Când agentul începe să uite ce face, sau după ce ai deschis o sesiune nouă, îi spui iar: „Citește AGENTS.md și docs/echipa/<numele tău>.md”.

Claude Code citește singur `CLAUDE.md`, Gemini CLI citește `GEMINI.md`, iar Codex citește `AGENTS.md`. Fișierul tău din `docs/echipa/` trebuie să i-l dai tu.

## Deciziile comune (aceleași pentru toți)

**Fișierele în MinIO, toate criptate prin `packages/pqcrypto`:**

```
tracks/{track_id}/master.wav
tracks/{track_id}/stems/vocals.wav, instrumental.wav
tracks/{track_id}/variants/{variant_type}.wav
tracks/{track_id}/clips/{clip_id}.mp4, {clip_id}.jpg
tracks/{track_id}/release/{release_id}.zip
```

**Variantele:** `original`, `sped_up`, `slowed_reverb`, `bass_boost`, `acapella`, `karaoke`, `mashup`

**Cozile RQ:** `gpu`, `audio`, `video`, `radar`

**Progresul unui job:** worker-ul scrie în Redis, în hash-ul `job:{job_id}`, câmpurile `status`, `step`, `progress` (0–100) și `error`. Apoi publică pe canalul `jobs:{job_id}`. API-ul îl trimite mai departe interfeței prin SSE.

**Stările unui job:** `queued` → `running` → `done` sau `failed`

Formele exacte ale datelor sunt în `packages/contracts`. Dacă ceva de aici diferă de contract, contractul câștigă.
