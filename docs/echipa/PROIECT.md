# Proiectul pe scurt

Stare la `02f4255` din `main` (2026-12-12). Ce e scris aici vine din cod și din documentele repo-ului; unde nu am putut verifica, scrie „Necunoscut”.

## Ce construim

Multivers face variantele oficiale ale unei piese (sped up, slowed + reverb, bass boost, acapella, karaoke, mashup), câte un clip 9:16 pentru fiecare variantă și un radar care găsește pe YouTube variantele neoficiale. Artistul aprobă de pe telefon. Echipa Quaternion, Hackstage 2026, 12–13 decembrie. Sursa: [README-ul din rădăcină](../../README.md).

**Ce contează cel mai mult:** drumul demo, cap-coadă, din [demo.md](../demo.md): încarci piesa → 3 variante → un clip → aprobare pe telefon → radar. Restul vine după.

## Harta zonelor

| Zonă | Ce face | Primește de la | Trimite către | Cum verifici | Responsabil |
| --- | --- | --- | --- | --- | --- |
| `packages/contracts` | Formele datelor, cozile, stocarea, datele de test | nimeni | toți | `python -m pytest packages/contracts/tests` | Mihai |
| `apps/api` | Încărcări, job-uri în cozi, progres live (SSE), texte de la Claude, aprobări | contract, Redis | interfață, worker-e | `python -m pytest` din `apps/api` | Mihai |
| `workers/audio` | Analiză, separare, variante, mashup, mastering | contract, cozile `audio` și `gpu` | stocare, API | [workers/audio/README.md](../../workers/audio/README.md) | Mihai |
| `workers/video` | Șabloane Remotion, randare, tăierea clipurilor, pachetul ZIP | contract, coada `video`, varianta audio | stocare, API | README-urile din fiecare subfolder (pe branch-urile `andrei/*`) | Andrei |
| `workers/radar` | Căutare YouTube, potrivire, clasificare | contract, coada `radar` | API | pe branch-ul `ana/radar` | Ana |
| `packages/pqcrypto` | Criptarea fișierelor, semnătura ML-DSA | nimeni | stocare, API | Necunoscut: în `main` e doar README | Ana |
| `infra` | Docker Compose, Caddy | toate serviciile | rulare | Necunoscut: în `main` e doar README | Ana |
| `apps/web` | Interfața Next.js | API, tipurile din `packages/contracts/generated/types.ts` | utilizator | Necunoscut: în `main` e doar README | Iustin |
| `scripts` | Date demo, worker simulat, verificări, pornire pe Windows | API, contract | toți | `python scripts/verifica_complet.py` | Mihai |
| `docs` | Scenariul demo, contextul echipei, acest hub | toți | toți | linkurile din pagini | toți |

Responsabilii vin din tabelul din [AGENTS.md](../../AGENTS.md). Fișierele din rădăcină (`README.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.env.example`, `.gitignore`) nu au responsabil scris; până acum le-a modificat doar Mihai.

## Două drumuri de urmat prin cod

**1. Un clip, de la buton la fișier** (trece prin API, contract, coadă, worker, stocare)

1. Interfața cere `POST /tracks/{id}/variants`: `start_variants` în `apps/api/app/routers/tracks.py`.
2. `domain.start_variants` (`apps/api/app/domain.py`) creează variantele, clipurile și job-urile.
3. `Jobs.create` și `rq_enqueue` (`apps/api/app/services/jobs.py`) pun job-ul în coada din `JOB_FUNCTIONS` (`packages/contracts/multivers_contracts/jobs.py`). Pentru clip: coada `video`, funcția `multivers_render.worker.render_clip`, payload `ClipJob`.
4. Worker-ul citește și scrie fișiere doar prin `multivers_contracts.storage` și raportează cu `report()`: hash-ul Redis `job:{id}`, canalul `jobs:{id}`.
5. `Jobs.sync` aplică rezultatul. Din el ia doar câmpurile din `WORKER_FIELDS`; restul rămân cum le-a editat omul.
6. Interfața vede progresul la `GET /jobs/{id}/events` și fișierul la `GET /clips/{id}/video`.

Verificare: `apps/api/tests/test_worker_results.py` (de exemplu `test_clipul_randat_pastreaza_hook_ul_editat`) și, pentru tot drumul, `scripts/verifica_complet.py`. Până e gata un worker real, coada lui e servită de `scripts/worker_demo.py`.

**2. O schimbare de contract** (granița comună a tuturor)

1. Mihai schimbă modelele din `packages/contracts/multivers_contracts/`.
2. Rulează `packages/contracts/scripts/generate.py` și `packages/contracts/scripts/make_mocks.py`, care refac `generated/schema.json`, `generated/types.ts` și `mocks/`.
3. Interfața importă tipurile din `generated/types.ts`; worker-ele validează payload-ul cu modelele Pydantic. Câmpurile necunoscute sunt refuzate (`extra="forbid"`), deci un worker rămas pe contractul vechi pică la validare.
4. Schimbarea se trece în [SCHIMBARI.md](SCHIMBARI.md) (propunere, vezi `P-COM-2` din [DIRECTIVE.md](DIRECTIVE.md)).

## Drumul demo: ce e real și ce e simulat

Stare la `main` după merge-urile #1–#4 (2026-12-12, ținut de Mihai, `P-DEMO-2`). „Verificat” spune unde a rulat cap-coadă; pe Windows, cu worker-ele reale, testul mare se face pe PC-ul lui Iustin (`D-8`).

| Pasul din [demo.md](../demo.md) | Cod real | Unde e | Verificat | Dacă lipsește |
| --- | --- | --- | --- | --- |
| 1. Încarcă masterul, apar tempo-ul și tonalitatea | încărcarea: API; analiza: `workers/audio` | API în `main`; `workers/audio` pe `mihai/audio`, cu pull request | API: Linux și Windows; analiza reală: Linux | `scripts/worker_demo.py`: tempo și tonalitate de test |
| 2. Generează variantele, cu progres live | `workers/audio` | `mihai/audio`, cu pull request | Linux, cu modelul de separare pentru procesor; pe placă video și pe Windows, nu încă | `worker_demo.py`: sped up și slowed prin schimbarea vitezei |
| 3. Ascultă comparația A/B | `apps/web` | `main` (#5, #8) | Linux, cu API-ul real; Windows, pe datele de test (Iustin) | — |
| 4. Clipul, cu hook-ul scris de Claude | textele: API; randarea: `workers/video` | `main` | Linux, Remotion real; hook-urile de la Claude: Windows | `worker_demo.py`: clip făcut cu ffmpeg |
| 5. Aprobarea pe telefon, semnată ML-DSA | API, `packages/pqcrypto`, `apps/web` | `main`; interfața în `main` | semnătura: Linux; telefonul: neîncercat | fără pqcrypto: aprobare nesemnată |
| 6. Radarul | `workers/radar` | `main` (#1, #6) | Linux: fără `YOUTUBE_API_KEY`, „Noapte pe A2” încărcată din nou primește rezultatele salvate | `worker_demo.py`: rezultatele din `mocks/radar.json` |
| 7. Mina de aur | API (`GET /goldmine`), `apps/web` | API în `main`; interfața în `main` | Linux | — |

## Cuvintele proiectului

| Cuvânt | Înseamnă |
| --- | --- |
| piesă (`Track`, `trk_`) | masterul încărcat de artist |
| variantă (`Variant`, `var_`) | o versiune audio a piesei |
| clip (`Clip`, `clp_`) | video 9:16 pentru o variantă |
| hook | textul mare de pe clip, câte unul pe limbă, în `clip.hooks` |
| job (`Job`, `job_`) | o lucrare dintr-o coadă, cu stările `queued` → `running` → `done` sau `failed` |
| cheie de stocare | calea unui fișier, de forma `tracks/{track_id}/...`; niciodată un URL |
| drumul demo | pașii din [demo.md](../demo.md) |

## Ce nu se știe sau lipsește (la `72eb35a`)

- `apps/web`, `workers/audio`, `packages/pqcrypto` și `infra` au în `main` doar README-uri. `packages/pqcrypto` și `infra` au cod în pull requestul nr. 2. Branch-ul `iustin/web` nu există pe GitHub, deci starea interfeței nu se poate vedea din repo.
- Cât timp `packages/pqcrypto` nu e instalat, stocarea scrie fișierele necriptate (`multivers_contracts/storage.py`, `encryption_enabled`), deși documentele spun „toate criptate”. După ce e instalat în API, trebuie instalat în fiecare worker, altfel citirea dă eroare.
- [README-ul din rădăcină](../../README.md) descrie pornirea cu `infra/docker-compose.yml`, care nu există în `main` (e în pull requestul nr. 2). Drumul care merge azi e `scripts/windows/porneste.cmd`.
- `mihai.md` vorbește de `hook_text`; contractul are `hooks`.
- Worker-ul video a fost verificat doar pe Linux, cu Redis simulat (vezi [stare/andrei.md](stare/andrei.md)). Pentru radar, mediul de verificare nu e scris. O verificare pe Windows, cu Redis real, nu apare nicăieri în repo.
- Nu există verificări automate la push (niciun folder `.github`). Testele le rulează fiecare, de mână.
- Am citit `main` întreg și, din celelalte branch-uri, lista de fișiere și istoricul. Codul interfeței și al zonei audio nu există încă, deci nu a fost citit.
