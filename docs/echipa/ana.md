# Ana · radarul, securitatea, infra

## Proiectul pe scurt

Multivers face variantele oficiale ale unei piese: sped up, slowed + reverb, bass boost, acapella, karaoke și mashup. Pentru fiecare variantă generează un clip UGC 9:16, cu hook scris de Claude. Un radar găsește pe YouTube variantele neoficiale, ca să fie revendicate prin Content ID. Artistul aprobă totul de pe telefon, cu semnătură post-cuantică. Suntem echipa Quaternion la Hackstage 2026 (12–13 decembrie, București).

## Echipa

| Om | Zona |
| --- | --- |
| Mihai | api, contract, audio, integrare, pitch; verifică securitatea cu Mythos la final |
| Andrei | video |
| Iustin | interfața |
| Ana | `workers/radar`, `packages/pqcrypto`, `infra` |

Ai două conturi Claude de 20$. **Folosește Sonnet și sesiuni scurte, cu o sarcină precisă.** Când unul rămâne fără limită, treci pe celălalt și îi dai același context.

## Contul 1: radarul
**Branch:** `ana/radar`. **Lucrează în:** `workers/radar`.

1. **`search.py`:** căutări YouTube Data API după titlul piesei + „sped up”, „slowed”, „reverb”, „nightcore”, „bass boosted”, „8d”, „karaoke”. Ai cam 100 de căutări pe zi, deci memorează rezultatele.
2. **`match.py`:**
   - amprenta Chromaprint pe un fragment audio;
   - scorul de potrivire (0–100 %) față de piesă;
   - deduplicarea videourilor reurcate.
3. **`classify.py`:** tipul variantei, cu `claude-haiku-5-5`, din titlu și descriere.
4. **Mina de aur o calculează API-ul** din videourile pe care le trimiți. Tu trimiți doar lista de `RadarVideo`, cu vizualizările corecte.
5. **`worker.py`:** funcția `multivers_radar.worker.scan(job_id, payload)` pentru coada `radar`. Payload-ul e `RadarScanJob`, iar la final trimiți `JobResult(kind="radar", data=[...RadarVideo])`. Detaliile și un exemplu sunt în `docs/echipa/README.md`, „Cum scrie un worker”.
6. **Pentru demo:** un set de rezultate salvate în `workers/radar/fixtures`, ca să nu depindem de cota YouTube în fața juriului.

**Trimiți:** `RadarVideo`, după `packages/contracts`. Câmpurile:
- titlu, canal, tip, potrivire %, vizualizări;
- data găsirii, starea: nou, revendicat sau partener.

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/ana.md și workers/radar/README.md. Ești agentul Claude al Anei și scrii doar în workers/radar. Începe cu search.py: căutări YouTube Data API pentru o piesă și sufixele din docs/echipa/ana.md, cu rezultatele memorate local, ca să nu consumi cota. Cheia vine din YOUTUBE_API_KEY. Scrie și testele, cu răspunsuri YouTube salvate.
```

## Contul 2: securitatea post-cuantică și infra
**Branch:** `ana/securitate`. **Lucrează în:** `packages/pqcrypto`, `infra`.

1. **`packages/pqcrypto/envelope.py`:** criptarea în plic.
   - Fiecare fișier se criptează cu AES-256-GCM, cu o cheie nouă.
   - Cheia lui e încapsulată hibrid, cu ML-KEM-768 + X25519.
   - Funcții: `encrypt_bytes`, `decrypt_bytes`, `encrypt_file`, `decrypt_file`.
2. **`sign.py`:** semnături ML-DSA-65 pentru:
   - aprobarea artistului (variantă, decizie, dată);
   - manifestul pachetului de lansare.
3. **`keys.py`:** generarea și încărcarea cheilor (calea din `MULTIVERS_MASTER_KEY_PATH`).
4. **Testele:** și cazurile care trebuie să eșueze, adică o cheie greșită, un fișier modificat sau o semnătură modificată.
5. **`infra/docker-compose.yml`:** web, api, worker-ele (audio, video, radar), postgres, redis.
   - Fără MinIO: nu mai are binare și imagini open-source. Fișierele stau în `data/obiecte`, montat ca volum comun în api și în worker-e (`MULTIVERS_STORAGE=local`, `MULTIVERS_STORAGE_DIR=/app/data/obiecte`).
   - Totul rulează **local**, pe un singur calculator. Interfața se deschide în browser la `http://localhost:3000`.
   - Fără deploy, tunel sau domeniu.
   - Interfața ascultă pe `0.0.0.0:3000`. Așa, un telefon din același Wi-Fi deschide pagina de aprobare la adresa laptopului din rețea, de exemplu `http://192.168.x.x:3000/aprobare/...`.
   - Worker-ul audio folosește GPU-ul dacă există (NVIDIA, CUDA). Fără GPU merge pe CPU, cu Demucs, doar mai încet.
6. **`infra/caddy/Caddyfile`, ultimul pas, doar dacă rămâne timp:**
   - Caddy local, cu HTTPS și schimb de chei X25519MLKEM768, în fața web și api, pe `https://localhost`.
   - Dacă nu iese, demo-ul merge și fără el.

**Ce așteaptă API-ul și worker-ele de la `multivers_pqcrypto`** (sunt deja legate și o folosesc automat când e instalată):
```python
from multivers_pqcrypto import envelope, sign
envelope.encrypt_bytes(data: bytes) -> bytes        # tot ce trebuie pentru decriptare e în octeții întorși
envelope.decrypt_bytes(blob: bytes) -> bytes
sign.sign(message: bytes) -> tuple[bytes, str]      # semnătura ML-DSA-65, id-ul cheii
sign.verify(message: bytes, signature: bytes, key_id: str) -> bool
```
Cheile le încarci tu din `MULTIVERS_MASTER_KEY_PATH` (le generezi la prima rulare, dacă lipsesc). Legătura e în `packages/contracts/multivers_contracts/storage.py` și `apps/api/app/services/signing.py`: nu le modifica, doar respectă numele de mai sus.

**Reguli:**
- fără criptografie scrisă de mână, doar biblioteci verificate (de exemplu liboqs-python sau cryptography), trecute în README cu motivul;
- cheile nu intră niciodată în git.

**Prompt de început:**
```
Lucrezi în repo-ul Multivers. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/ana.md și packages/pqcrypto/README.md. Ești agentul Claude al Anei și scrii doar în packages/pqcrypto și infra. Începe cu envelope.py: AES-256-GCM pe fișier, cu cheia încapsulată hibrid ML-KEM-768 + X25519, folosind doar biblioteci verificate. Scrie testele, inclusiv cele care trebuie să eșueze (cheie greșită, date modificate).
```

## Ordinea și ce înseamnă gata

1. **Până sâmbătă seara, pentru demo:**
   - radarul întoarce videourile salvate pentru „Noapte pe A2”;
   - `encrypt`/`decrypt` și `sign`/`verify` merg și au teste;
   - `docker compose up` pornește postgres și redis, local, cu `data/obiecte` montat în api și worker-e.
2. Mina de aur; apoi Caddy cu HTTPS post-cuantic, dacă rămâne timp.
3. **Duminică dimineața:** Mihai verifică totul cu Mythos. Repari ce găsește.
