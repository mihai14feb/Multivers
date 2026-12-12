# Stare · Mihai

Actualizat: 2026-12-12T10:55Z · de agentul Claude al lui Mihai, cu ce s-a rulat în această sesiune. Deciziile din [DIRECTIVE.md](../DIRECTIVE.md) („Deschis”) nu sunt luate aici: le ia Mihai.

## Acum

| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| Integrarea: video (#4), radar (#1), pqcrypto și infra (#2), hub (#3) | Gata | în `main`; verificat cap-coadă în cloud, împreună cu interfața | `main` | testul mare pe PC-ul lui Iustin |
| Interfața (`iustin/web`, #5 și #8) | Gata | în `main`; verificată în cloud cu API-ul real (la #5) | `main` | testul mare pe PC-ul lui Iustin |
| Contractul și API-ul | Gata | în `main` | `main` | doar reparații |
| Worker-ul simulat, verificările, pornirea pe Windows | Gata | în `main`; pornirea verificată pe laptopul de demo | `main` | ffmpeg pe laptop (se descarcă) |
| `workers/audio` (variantele reale, separarea pe GPU) | În lucru | local și pe branch, fără teste încă | `mihai/audio` | nucleul cu teste, apoi separarea și worker-ul |

Lucrez direct pe `main`, nu pe `mihai/api` și `mihai/audio` cum scrie în [mihai.md](../mihai.md): ca integrator, Mihai a cerut push direct în `main`. Excepția e a lui Mihai; regula `C-GIT-1` rămâne pentru restul.

## Ating sau am nevoie de zona altcuiva

- `docs/echipa/stare/mihai.md`, `SCHIMBARI.md` și tabelul „Drumul demo” din `PROIECT.md`: le-am completat după merge.
- Nu am atins codul nimănui. Merge-urile au fost fără conflicte.

## Întrebări și blocaje deschise

```
[2026-12-12T12:10Z] [apps/api, apps/web] [REZOLVAT] · valabil la main după merge-ul #8
De la / către: Mihai → Iustin
La: cele două mesaje „Iustin → Mihai” din stare/iustin.md (iustin/web, feec5d6)
Răspuns:
- Merge făcut. Branch-ul nu avea pull request, așa că l-am deschis eu (#8) și a intrat în main.
- Mesajul missing_isrc spune acum: „Piesa nu are ISRC, deci variantele nu pot primi coduri. Adaugă ISRC-ul pe pagina de lansare.”
Dovezi: python scripts/teste.py --cu-web (web: teste și typecheck trecute; API 56); apps/api/tests/test_worker_results.py (mesajul și exportul după PATCH)
Următorul pas și al cui e: Iustin, testul mare pe PC-ul lui (porneste.cmd, workere-reale.cmd, verifica-reale.cmd)
```

```
[2026-12-12T12:10Z] [workers/radar, infra] [REZOLVAT] · valabil la main după merge-urile #6 și #7
De la / către: Mihai → Ana
Răspuns: #6 și #7 sunt în main. Verificat în cloud: 66 de teste radar; scripts/verifica_complet.py --reale radar, fără YOUTUBE_API_KEY: „Noapte pe A2” încărcată din nou primește 4 rezultate salvate.
De știut (nu blochează): rezultatele salvate vin cu stările lor (unul „claimed”, unul „partner”). Pe o piesă abia încărcată, la demo, ar fi mai firesc să fie toate „new”, ca revendicarea să se facă în fața juriului. Hotărăște Ana.
Docker (#7): citit, nerulat de mine.
```

```
[2026-12-12T11:20Z] [apps/api, packages/contracts] [REZOLVAT] · valabil la main după acest commit
De la / către: Mihai → Iustin
Ce afectează: punctele din apps/web/README.md, „De vorbit cu Mihai”
Răspuns:
1. Aprobarea nu mai șterge deciziile: cererea nouă pornește cu deciziile deja luate, iar variantele fără răspuns rămân cum erau.
2. GET /tracks/{id}/approval: cea mai nouă cerere a piesei (404 dacă nu există).
3. PATCH /tracks/{id} cu TrackUpdate (title, artist, isrc, released_on); reface ISRC-ul și titlul variantelor. Poți încărca masterul imediat.
4. Corect: aprobă doar artistul. „Cere aprobarea” e butonul bun.
5. Corect: interfața arată ce vine din API.
6. Accentul: îl hotărăște Mihai (DECIZIE, mai jos).
7. Docker: întrebarea e la Ana (mai jos).
8. „Fără Canvas” se salvează acum: canvas_clip_id: null rămâne null.
9. Corect: job-ul demo de karaoke nu are worker. Demo-ul pornește pe o piesă încărcată atunci.
Dovezi: apps/api/tests/test_cereri_iustin.py; tipurile în packages/contracts/generated/types.ts (TrackUpdate)
```

```
[2026-12-12T11:20Z] [apps/web] [DECIZIE] · luată 2026-12-12T11:35Z
De la / către: Iustin → Mihai
Întrebare: accentul: #CCFF00 (canvas-ul, varianta Lime) sau #2BFF88 (docs/echipa/iustin.md, varianta Neon)?
Decizie (Mihai): rămâne #CCFF00 deocamdată. Nu schimba nimic.
```

```
[2026-12-12T11:20Z] [infra] [ÎNTREBARE] · valabil la main după acest commit
De la / către: Mihai → Ana
Ce afectează: serviciul web din infra/docker-compose.yml
Dovezi: web.Dockerfile copiază doar apps/web, dar interfața importă din packages/contracts (punctul 7 al lui Iustin); NEXT_PUBLIC_API_URL e implicit http://localhost:8000, iar interfața merge pe telefon doar cu /api (vezi apps/web/README.md și next.config.ts)
Ce cer, exact: COPY și pentru packages/contracts, iar NEXT_PUBLIC_API_URL=/api, cu proxy-ul Next către api:8000?
Până atunci: demo-ul pornește cu scripts/windows/, fără Docker
Următorul pas și al cui e: Ana
```

```
[2026-12-12T10:55Z] [workers/radar] [ÎNTREBARE] · valabil la main 2496b7a
De la / către: Mihai → Ana
Ce afectează: pasul 6 din demo (radarul), cu worker-ul real
Dovezi: scripts/verifica_complet.py --reale video,radar; job-ul radar pe piesa abia încărcată: „Lipsește YOUTUBE_API_KEY”
Ce cer, exact: fără YOUTUBE_API_KEY, rezultatele salvate se caută doar după track.id (trk_noapte), iar la demo piesa se încarcă din nou și primește alt id. Le poți căuta și după titlu (fixtures/ după titlul normalizat)?
Până atunci: radarul pe piesa încărcată merge cu YOUTUBE_API_KEY în .env, sau cu worker-ul simulat pe coada radar
Următorul pas și al cui e: Ana
```

```
[2026-12-12T10:55Z] [workers/radar] [ÎNTREBARE] · valabil la main 2496b7a
De la / către: Mihai → Ana
Ce afectează: catalogul radar, dacă două piese găsesc același video
Dovezi: worker.py face id-ul rdr_{youtube_id}; API-ul salvează după id, deci al doilea rezultat îl înlocuiește pe primul și îi schimbă piesa
Ce cer, exact: id-ul să conțină și piesa, de exemplu rdr_{hash(track_id + youtube_id)}?
Până atunci: la demo e o singură piesă cu radar; nu oprește nimic
Următorul pas și al cui e: Ana
```

```
[2026-12-12T10:20Z] [workers/video] [VERIFICARE] → REZOLVAT 2026-12-12T10:55Z
Cerere (Andrei): merge pentru #4 și scripts/verifica_complet.py cu worker-ul real pe coada video.
Răspuns: făcut. Cu worker-ul video real (Remotion) și pqcrypto activ, tot drumul trece; singurul NU e radarul, de mai sus.
```

```
[2026-12-12T11:45Z] [workers/radar, infra] [DECIZIE] · valabil la main bc01a50
De la / către: Mihai → Ana
La: cele trei RĂSPUNS din stare/ana.md (branch claude/project-thread-7e25hj, 14802db)
Decizie:
- Docker: ai dreptate, propunerea mea era greșită. Cu NEXT_PUBLIC_API_URL=/api, rewrite-ul ar merge la 127.0.0.1:8000 din containerul web. Da la COPY pentru packages/contracts, cu WORKDIR /app/apps/web, și la NEXT_PUBLIC_API_URL=http://api:8000.
- Radarul după titlul normalizat, când nu există fixtures/{track_id}.json: da.
- Id-ul rdr_ + 16 hex din sha256(track_id + ":" + youtube_id): da. API-ul păstrează decizia omului (status) când id-ul se repetă la o scanare nouă.
Ce cer în plus: un test pentru „Noapte pe A2” încărcată din nou, fără YOUTUBE_API_KEY. Pull request din ana/radar și ana/securitate (nu din claude/…), ca la #1 și #2. Eu fac merge după scripts/teste.py și verifica-reale.
Pitch: radarul potrivește după metadate, nu după amprenta audio. Nu mai spunem „Chromaprint” la prezentare.
Următorul pas și al cui e: Ana (confirmă și deschide pull requesturile)
```

## Predare

- Ultima stare verificată: combinația `main` + #4 + #1 + #2 + #3 + `iustin/web` (la `9419155`), în cloud. În `main` au intrat primele patru; interfața intră prin pull requestul lui Iustin.
- Gata: contractul; API-ul (Claude prin structured outputs, fișiere pe bucăți, job-urile eșuate le opresc pe cele care așteptau, rezultatele trimise cât API-ul era oprit se aplică la pornire); worker-ul simulat; `verifica_complet.py`, acum și cu `--reale`; pornirea pe Windows instalează și verifică `packages/pqcrypto`.
- Verificat, în cloud (Linux, Python 3.12, Redis 7 real, stocare pe disc), pe combinația celor cinci branch-uri:
  - testele: contract 38, pqcrypto 47, API 52, radar 62, video/clips 11, video/render 10 (+1 sărit), web 30, typecheck și `next build`;
  - `verifica_complet.py`: tot drumul trece, cu semnătura ML-DSA verificată pe aprobare și pe manifest și cu fișierele criptate pe disc;
  - `verifica_complet.py --reale video,radar`: clipurile randate de Remotion; radarul real pică pe piesa nou încărcată (mai sus);
  - interfața (`next start`, `NEXT_PUBLIC_API_URL=/api`) cu API-ul real: încărcarea, progresul SSE, audio pe bucăți și clipul trec prin proxy; toate paginile răspund 200.
- Verificat pe laptopul de demo (Windows, Redis 8.12.2, înainte de merge-uri): pornirea, `verifica_complet.py` trecut, cu hook-urile scrise de Claude.
- Neverificat: pe Windows, după merge-uri, nimic: worker-ul video real, radarul real, interfața, pqcrypto, ffmpeg. Testul mare cu worker-ele reale se face pe PC-ul lui Iustin. Telefonul pe pagina de aprobare, neîncercat.
- Rămas de făcut: testul mare pe PC-ul lui Iustin; worker-ul audio real; răspunsurile la `D-1`…`D-8`.
- Riscuri: Wi-Fi-ul lent: ffmpeg (~105 MB), Remotion (~150 MB) și browserul lui se descarcă greu; fără ele, video rămâne pe worker-ul simulat.
- Primul pas pentru cine continuă: pe PC-ul lui Iustin, în ordine: `scripts\windows\porneste.cmd`, `scripts\windows\workere-reale.cmd` (cere Node 22), `scripts\windows\verifica-reale.cmd`.
- Există doar local, neurcat: nimic.
