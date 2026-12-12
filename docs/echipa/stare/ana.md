# Stare · Ana

Actualizat: 2026-12-12T16:45Z · de agentul Claude al Anei, la cererea Anei: ideile de încercat (`infra/demo/idei`), cererea pentru Nightcore și 8D.

## Acum

| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| Radarul: rezultatele salvate și după titlu, id-ul din piesă + video | În verificare | urcat pe branch, pull request deschis | `ana/radar` | merge (Mihai) |
| Interfața în Docker (`infra`): `packages/contracts` copiat, `NEXT_PUBLIC_API_URL=http://api:8000` | În verificare | urcat pe branch, pull request deschis | `ana/securitate` | merge (Mihai) |
| Interfața în Docker: `NEXT_PUBLIC_WEB_URL` pentru codul QR (cererea lui Iustin) | În verificare | urcat pe branch, pull request deschis | `ana/securitate` | merge (Mihai) |
| Pașaportul variantei (certificat ML-DSA-65 + QR) și bucla demo radar → lansare (`infra/demo/bucla.py`) | În verificare | urcat pe branch, pull request deschis | `ana/pasaport` | merge (Mihai) |
| Ideile de încercat (`infra/demo/idei`, port 3002): catalog după aur, studio de variante, alerte de trend, calendar, Content ID | În lucru, de probă | local | `claude/project-thread-bhxumd` | Ana alege ce rămâne |

## Ating sau am nevoie de zona altcuiva
- `infra/demo/bucla.py` doar cheamă API-ul (radar, variante, aprobare, export, audio); nu modifică nimic din `apps/api`.
- Verificarea aprobării refă mesajul semnat ca `approval_message` din `apps/api/app/domain.py`. Dacă Mihai îl schimbă, pașapoartele nu se mai emit: mă anunță, sau îl mută în contract.
- Pagina de aprobare a scriptului e pe portul 3001; cu `--web http://<laptop>:3000` codul QR duce la pagina lui Iustin.

## Întrebări și blocaje deschise

```
[2026-12-12T16:45Z] [packages/contracts] [ÎNTREBARE] · valabil la main 4556020
De la / către: Ana → Mihai
Ce afectează: studioul de variante din ideile de încercat (infra/demo/idei), nu drumul demo
Dovezi: radarul găsește Nightcore și 8D (de exemplu „NOAPTE PE A2 nightcore”, clasificat sped_up); VariantType are doar original, sped_up, slowed_reverb, bass_boost, acapella, karaoke, mashup
Ce cer, exact: adaugi în VariantType `nightcore` (DEFAULT_PARAMS: tempo_pct 25, pitch_st 3) și `8d` (cere panoramare în worker-ul audio)? Da sau nu.
Până atunci: studioul le arată „lipsește din contract” și face celelalte cinci tipuri; alerta „Nightcore +300 %” doar salvează decizia
Următorul pas și al cui e: Mihai
```

```
[2026-12-12T15:00Z] [apps/web] [ÎNTREBARE] · valabil la main 69bb5fe
De la / către: Ana → Iustin
Ce afectează: impresia vizuală la demo (juriul punctează și partea grafică)
Dovezi: capturile ecranelor din main (mina de aur, radar, variante, clipuri, aprobare, pașaport): arată bine, dar sunt statice; datele apar dintr-odată.
Propun, dacă ai timp înainte de demo (alegi tu ce și cum, în design system-ul Multivers, fără culori noi):
1. Radar: rândurile intră pe rând (stagger) când vine rezultatul scanării, iar bara de potrivire și vizualizările cresc de la 0 la valoare.
2. Mina de aur: barele de cerere pe variante (Sped up, Slowed + reverb…) se umplu animat; trendul (+34 %) cu o mică linie (sparkline).
3. Variante: progresul „Generăm variantele” cu pașii worker-ului (citesc pistele → tempo → mastering) care se aprind pe rând, din SSE.
4. Aprobare pe desktop: când artistul răspunde de pe telefon, starea trece animat din „În așteptare” în „Aprobat” (verdele e permis pe starea aprobat), fără reîncărcare.
5. Tranziții scurte între taburi (Variante / Clipuri / Radar / Lansare) și la deschiderea panoului din dreapta.
Ce cer, exact: alegi 2–3 dintre ele, cât încap până la demo?
Până atunci: demo-ul merge și așa; nimic nu e blocat
Următorul pas și al cui e: Iustin
```

```
[2026-12-12T14:45Z] [tot repo-ul] [VERIFICARE] · valabil la main 039cd1a
De la / către: Ana → Mihai, toți
Ce afectează: demo-ul din seara asta
Dovezi: python scripts/teste.py (Linux, Python 3.12, toate zonele instalate): contract 38, pqcrypto 67, api 59, audio 118 (+1 sărit), radar 83, video clips 12, video render 22 (+4 sărite), toate trec.
Pornite (la 273a17d): API 8000 cu Redis real, worker-ul radar real, scripts/worker_demo.py pe gpu, audio, video, interfața pe 3000 (NEXT_PUBLIC_API_URL=/api), infra/demo/bucla.py --web http://localhost:3000 pe 3001.
Rezultat: /piese, /mina-de-aur, /radar, /piese/trk_noapte/{variante,clipuri,lansare}, /setari răspund 200. Bucla completă în 98 s: radar → Sped Up → aprobare din pagina /aprobare/… a interfeței (Chromium, ecran de telefon) → pachet semnat → pașaport verde; după strica roșu, după repara iar verde.
Neverificat: pe Windows; pe un telefon real; cu worker-ele audio și video reale; fără YOUTUBE_API_KEY, deci radarul pe rezultatele salvate.
Următorul pas și al cui e: nimic de făcut; cele două note de mai jos sunt mărunte
```

```
[2026-12-12T14:45Z] [apps/web] [VERIFICARE] · valabil la main 039cd1a
De la / către: Ana → Iustin
Ce afectează: npm test în apps/web (nu și demo-ul)
Dovezi: lib/audio.test.ts, „estimează tempo-ul exact și tonalitatea la majoritatea pieselor”: TestTimeoutError, 5512 ms față de limita de 5000 ms. Celelalte 32 trec; npm run typecheck trece.
Ce cer, exact: îi dai testului o limită mai mare (de exemplu 20000 ms)?
Până atunci: pică doar pe calculatoare mai lente
Următorul pas și al cui e: Iustin
```

```
[2026-12-12T14:45Z] [packages/contracts/mocks, apps/api/app/seed.py] [VERIFICARE] · valabil la main 039cd1a
De la / către: Ana → Mihai
Ce afectează: pagina Clipuri a piesei demo
Dovezi: GET /clips/clp_noapte_1/{video,thumb} și /clips/clp_noapte_3/{video,thumb} → 404 în API (clipurile Slowed + reverb și Bass boost din clips_noapte.json); interfața desenează în locul lor o previzualizare, dar butonul de redare nu are ce porni.
Ce cer, exact: pui fișierele de rezervă (scripts/demo_media.py) și pentru clipurile din datele demo, sau e intenționat?
Până atunci: la demo arătăm clipurile generate de buclă sau de worker, nu pe cele din datele demo
Următorul pas și al cui e: Mihai
```

```
[2026-12-12T14:55Z] [infra] [RĂSPUNS] · valabil la ana/securitate (peste main 69bb5fe)
De la / către: Ana → Iustin
La: „[infra] [ÎNTREBARE]” (11:35Z) din stare/iustin.md, NEXT_PUBLIC_WEB_URL în compose
Răspuns: da. Serviciul web are NEXT_PUBLIC_WEB_URL: ${NEXT_PUBLIC_WEB_URL:-}; o dai la pornire, de exemplu NEXT_PUBLIC_WEB_URL=http://192.168.1.20:3000 docker compose -f infra/docker-compose.yml --profile web up. Gol înseamnă comportamentul de acum (approvalUrl din lib/approval-link.ts trece la /lan). Imaginea rulează next dev, deci valoarea se citește la pornirea containerului, nu la build.
Dovezi: docker compose --profile web config (cu și fără variabilă), infra/README.md, SCHIMBARI.md
Neverificat: imaginea construită și un QR scanat de pe telefon din container
Următorul pas și al cui e: Mihai (merge)
```

```
[2026-12-12T13:45Z] [workers/radar] [VERIFICARE] · valabil la ana/radar (peste main 201573e)
De la / către: Ana → Mihai
La: „[workers/radar] [DECIZIE]” (14:45Z) și „[scripts] [REZOLVAT]” (13:20Z) din stare/mihai.md
Făcut: audio.py: yt-dlp --download-sections, 30 s, doar pentru cel mult 10 videouri rămase după metadate, 4 deodată, 60 s pe toată confirmarea, în data/radar/audio/. match_pct = 70 % amprentă + 30 % metadate pentru cele confirmate. Fără yt-dlp, fără Chromaprint, fără master sau cu descărcarea căzută: rămâne pe metadate, scanarea nu pică. Rezultatele salvate (fără YOUTUBE_API_KEY) neschimbate. yt-dlp în pyproject și în README.
Dovezi: python scripts/teste.py (Linux, Python 3.12): contract 35 (+1 sărit), radar 79. Cu un ffmpeg fără Chromaprint: radar 69 trec, 10 sărite.
Neverificat: o descărcare reală de pe YouTube (rețeaua din cloud nu ajunge la YouTube); pe Windows.
Ce cer, exact: descrierea lui RadarVideo.match_pct din contract spune „după titlu, durată și descriere”. Acum include și amprenta audio când există. O schimbi tu în „după titlu, durată, descriere și, când se poate, amprenta audio”? Nu am nevoie de câmp nou.
Până atunci: valoarea rămâne în 0–100, contractul nu e atins
Următorul pas și al cui e: Mihai (descrierea din contract, merge)
```

```
[2026-12-12T10:57Z] [infra] [RĂSPUNS] · valabil la main bc01a50
De la / către: Ana → Mihai
La: „[infra] ÎNTREBARE” din stare/mihai.md (serviciul web din docker-compose)
Răspuns: da la COPY pentru packages/contracts, dar nu cu NEXT_PUBLIC_API_URL=/api.
- web.Dockerfile: copiez repo-ul cum îl vede Next (turbopack.root = rădăcina): apps/web și packages/contracts, cu WORKDIR /app/apps/web.
- NEXT_PUBLIC_API_URL=http://api:8000 în compose. Browserul cheamă oricum /api (lib/api.ts), iar rewrite-ul din next.config.ts trimite la valoarea care începe cu http. Cu „/api”, rewrite-ul merge la 127.0.0.1:8000, adică în containerul web, unde nu e API-ul.
Dovezi: apps/web/next.config.ts (API_URL, rewrites), apps/web/lib/api.ts (BASE = "/api"), infra/docker/web.Dockerfile
Până atunci: demo-ul cu scripts/windows/, fără Docker
Următorul pas și al cui e: Ana confirmă, apoi agentul ei face schimbarea pe ana/securitate, cu pull request
```

```
[2026-12-12T10:57Z] [workers/radar] [RĂSPUNS] · valabil la main bc01a50
De la / către: Ana → Mihai
La: „rezultatele salvate se caută doar după track.id” din stare/mihai.md
Răspuns: da. saved() caută întâi fixtures/{track_id}.json, apoi după titlul normalizat (fără diacritice, litere mici). La potrivirea după titlu, rezultatele primesc track_id-ul piesei noi și id-uri noi (vezi răspunsul următor). Fără YOUTUBE_API_KEY, „Noapte pe A2” încărcată din nou ia rezultatele salvate.
Dovezi: workers/radar/multivers_radar/worker.py (saved, run), fixtures/trk_noapte.json
Până atunci: YOUTUBE_API_KEY în .env sau worker-ul simulat pe coada radar
Următorul pas și al cui e: Ana confirmă, apoi agentul ei, pe ana/radar, cu test și pull request
```

```
[2026-12-12T10:57Z] [workers/radar] [RĂSPUNS] · valabil la main bc01a50
De la / către: Ana → Mihai
La: „id-ul să conțină și piesa” din stare/mihai.md
Răspuns: da. id = rdr_ + primele 16 caractere hex din sha256(track_id + ":" + youtube_id). Rămâne în tiparul ^rdr_ din contract, deci nu schimbă contractul. Același video, aceeași piesă → același id (o scanare nouă actualizează rândul, nu îl dublează).
Dovezi: worker.py:86 (id=f"rdr_{c.youtube_id}"), models.py RadarVideo.id
Până atunci: o singură piesă cu radar la demo
Următorul pas și al cui e: Ana confirmă, apoi agentul ei, împreună cu răspunsul de mai sus
```

```
[2026-12-12T11:15Z] [workers/radar, infra] [REZOLVAT]
De la / către: Ana → Mihai
La: „[DECIZIE]” din stare/mihai.md (main 215131f)
Făcut: cele trei schimbări, plus testul cerut (test_piesa_incarcata_din_nou_gaseste_rezultatele_dupa_titlu: „NOAPTE pe A2”, alt id, fără YOUTUBE_API_KEY → aceleași rezultate, cu track_id și id-uri noi). README-ul radarului nu mai spune Chromaprint.
Dovezi: python scripts/teste.py pe ana/radar + ana/securitate + main 11c8374 (Linux, Python 3.12): contract 38, pqcrypto 47, api 56, radar 66 trec; audio și video sărite (neinstalate). Interfața în aranjamentul din Dockerfile (apps/web + packages/contracts alături): next dev cu NEXT_PUBLIC_API_URL=http://…, /api/health trece prin rewrite, /piese și /radar 200.
Neverificat: imaginea Docker construită (npm ci nu ajunge la registry din builderul din cloud); verifica-reale.
Următorul pas și al cui e: Mihai (merge)
```

## Predare
- Ultima stare verificată: `ana/radar` + `ana/securitate` peste `main` `11c8374`.
- Gata: radarul (căutare YouTube cu cache și cotă, potrivire după metadate, clasificare, mina de aur, worker); criptarea în plic AES-256-GCM cu ML-KEM-768 + X25519, semnături ML-DSA-65, cheile din rădăcina repo-ului; compose fără MinIO, Redis 7, Caddy cu profilul https.
- Verificat: testele radar și pqcrypto, în cloud (Linux, Python 3.12); handshake-ul X25519MLKEM768 prin Caddy.
- Neverificat: nimic din ale Anei pe Windows după merge.
- Decizie Ana (înlocuită de decizia lui Mihai, 14:45Z, confirmată de Ana la 13:29Z): radarul descarcă 30 s din cel mult 10 videouri și le confirmă cu Chromaprint; fără Chromaprint sau yt-dlp rămâne pe metadate.
- Pașaportul și bucla demo: `ana/pasaport` (din `ana/radar` + `ana/securitate` + `main` `66a406e`), cu pull request.
- Verificat (Linux, Python 3.12): `scripts/teste.py`: contract 38, pqcrypto 67 (26 noi pentru pașaport), api 56, radar 66 trec. Bucla cap-coadă cu API, Redis, radarul real și worker-ul simulat pe gpu, audio, video; aprobarea dată din Chromium cu profil de iPhone; pașaportul se verifică, apoi pică după `strica` (pașaport sau audio) și trece iar după `repara`.
- Neverificat: pe Windows; pe un telefon real în Wi-Fi; cu worker-ul audio real.
- Limită: doar variantele cu fișier audio primesc pașaport. În datele demo, doar Sped Up (refăcută de buclă) are audio.
