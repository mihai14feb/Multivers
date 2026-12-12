# workers/radar · variantele neoficiale

**Responsabil:** Ana (Claude, contul 1) · YouTube Data API (cam 100 de căutări pe zi), potrivire după metadate (titlu, durată, descriere), Claude Haiku pentru clasificare

```
workers/radar/
├── multivers_radar/
│   ├── search.py      căutări YouTube pe titlu + „sped up”, „slowed”, „nightcore” etc.
│   ├── match.py       amprentă Chromaprint, scor de potrivire, deduplicare
│   ├── audio.py       ~30 s descărcate cu yt-dlp, confirmate cu amprenta
│   ├── classify.py    ce tip de variantă e (Claude Haiku)
│   ├── goldmine.py    vizualizări neoficiale pe piesă → mina de aur
│   ├── idei.py        de probă: catalog după aur, alerte de trend, calendar, Content ID (infra/demo/idei)
│   └── worker.py      consumă coada radar
└── tests/
```

**Trimite:** `RadarVideo` după contract (titlu, canal, tip, potrivire %, vizualizări, data găsirii).

Pentru demo: un set de rezultate salvate, ca să nu depindem de cota YouTube în fața juriului.

## search.py

```
python -m multivers_radar.search "Noapte pe A2"
```

- Caută „titlu + sufix” pentru: sped up, slowed, reverb, nightcore, bass boosted, 8d, karaoke. Videourile găsite de mai multe căutări apar o singură dată.
- Aduce vizualizările (`videos.list`) și abonații canalelor (`channels.list`), câte 50 de id-uri pe apel.
- **Memoria:** totul se salvează în `data/radar/youtube_cache.sqlite` din rădăcina repo-ului (folderul cu `AGENTS.md`), oricare ar fi folderul din care pornești (ignorat de git). O căutare se refolosește 7 zile, vizualizările 24 de ore. Același titlu scris cu altă literă mare nu mai costă nimic.
- **Cota:** 10.000 de unități pe zi; o căutare costă 100, statisticile 1. Unitățile consumate se țin în aceeași bază. Când nu mai încape o căutare, sufixul se sare și apare în `SearchReport.skipped`. Cota se reface la miezul nopții, ora Pacificului (10:00 la noi).
- Cheia vine din `YOUTUBE_API_KEY`.
- Fără biblioteci noi: HTTP cu `urllib`, memoria cu `sqlite3`, ambele din Python.

Testele (`tests/test_search.py`) folosesc răspunsuri YouTube salvate în `tests/youtube` și nu ating rețeaua:
```
cd workers/radar && uv run --with pytest --with-editable ../../packages/contracts --no-project python -m pytest
```

## match.py

- `fingerprint(fișier, start_sec, length_sec, rate)`: amprenta Chromaprint, calculată de `ffmpeg` (formatul `chromaprint`, brut). Merge pe orice fișier audio sau video.
- `match_pct(amprenta_piesei, fișier)`: scorul de potrivire 0–100 % și viteza la care s-a potrivit. Pentru sped up, nightcore și slowed, încearcă vitezele din `RATES` (0,75–1,35) și inversează schimbarea de viteză înainte de amprentă, altfel Chromaprint nu le recunoaște.
- `dedupe(amprente, vizualizări)`: grupează videourile reurcate (potrivire ≥ 85 %) și îl păstrează pe cel cu cele mai multe vizualizări.
- Scara: 0 % înseamnă cât de asemănătoare sunt două piese fără legătură (`RANDOM_SIMILARITY = 0.65` din biți), 100 % înseamnă identic. Pragurile sunt calibrate pe audio sintetic; le ajustăm pe videouri reale.
- `fingerprint_key(cheie)`: amprenta unui fișier din stocare (de exemplu masterul), citit doar prin `multivers_contracts.storage` (`make_client`, `bucket_name`, `get_bytes`), de pe disc din `data/obiecte`.
- Cere `ffmpeg` cu Chromaprint (`ffmpeg -muxers` arată `chromaprint`). ffmpeg „essentials” de pe Windows nu-l are: vine ffmpeg „full” prin stick. Fără el, scanarea rămâne pe metadate, iar testele care cer amprenta se sar.

## audio.py

Decizia lui Mihai (stare/mihai.md, 14:45Z): radarul confirmă variantele după sunet. Mihai știe că descărcarea încalcă termenii YouTube și își asumă riscul pentru concurs.
- Doar videourile rămase după potrivirea pe titlu, durată și descriere, cel mult 10, în ordinea scorului.
- Din fiecare, doar 30 s (`yt-dlp --download-sections`), după primele 30 s când videoul e destul de lung, în `data/radar/audio/` (ignorat de git; un clip descărcat se refolosește).
- 4 descărcări deodată și 60 s pentru toată confirmarea; ce nu e gata până atunci rămâne pe metadate.
- Viteza estimată din durată alege primele 4 viteze încercate la amprentă.
- `match_pct = 70 % amprentă + 30 % metadate` pentru videourile ascultate; videourile care ajung sub 30 % se scot.
- Sunetul doar confirmă: un video cu amprenta de cel puțin 50 % (`AUDIO_MIN_PCT`) primește scorul combinat și se numără „confirmat după sunet”. Sub 50 % rămâne pe metadate, fiindcă amprenta pică și la variantele adevărate când viteza nu e nimerită la ~0,25 % (măsurat pe Dell cu „Rampampam”: nightcore și slowed reale între 0 și 40 %).
- Scorurile după sunet se păstrează în `data/radar/audio/scoruri.json` (pe master și pe `SCORE_VERSION`), ca o scanare nouă să nu le calculeze din nou; pe Windows, o bucată durează 5-10 s.
- Dacă lipsește yt-dlp sau Chromaprint, masterul nu se poate citi sau descărcarea pică, scanarea se termină normal, pe metadate.
- Testele nu ating rețeaua: descărcarea e simulată (`tests/conftest.py` o blochează în toate testele, în afară de cele marcate `descarcari`).

## classify.py

- `Classifier().classify(titlu_piesă, [(titlu, descriere), ...])` întoarce `VariantType` sau `None` pentru fiecare video.
- Întreabă `claude-haiku-5-5` câte 40 de videouri pe apel, cu răspuns structurat (`messages.parse`). `None` înseamnă că nu e o variantă: altă piesă, cover, reacție sau 8D (contractul nu are tip pentru 8D).
- Fără `ANTHROPIC_API_KEY`, sau dacă Claude nu răspunde, folosește reguli după cuvinte, ca demo-ul să nu se oprească.

## goldmine.py

- `goldmine(piese, videouri_radar, variante)` întoarce `GoldmineItem` pe piesă, sortate după vizualizări: vizualizările neoficiale adunate, varianta cea mai cerută (`top_variant` și `demand`), câte variante oficiale sunt gata, trendul față de perioada anterioară. Videourile ignorate nu se numără.

## Pornirea worker-ului

```
uv pip install -e packages/contracts -e workers/radar    # din rădăcina repo-ului
rq worker radar --url $REDIS_URL
rq worker -w rq.worker.SimpleWorker radar --url redis://127.0.0.1:6379/0    # pe Windows
```

## metadata.py

Potrivirea estimată, fără audio, doar din ce dă YouTube Data API (`videos.list` cu `snippet,statistics,contentDetails`, tot 1 unitate):
- **titlu și descriere (55 %):** cât din titlul piesei și din numele artistului apare, după ce scoatem sufixele (sped up, slowed, 1 hour, lyrics…) și diacriticele;
- **durată (25 %):** durata piesei / durata videoului dă viteza (128 s față de 160 s = 1,25). Contează dacă se potrivește cu tipul: sped up 1,08–1,6, slowed 0,6–0,95, restul ~1. Buclele lungi (1 oră) nu se judecă;
- **semnale (20 %):** link spre original (YouTube, Spotify, Apple Music, Deezer) cu artistul creditat, taguri cu titlul piesei, categoria Music.

Reurcările: același tip, durată la ±2 s și titlu normalizat aproape identic. Ponderile sunt alese de noi, nu calibrate pe date reale.

## worker.py

- `multivers_radar.worker.scan(job_id, payload)` pentru coada `radar`: caută, clasifică, apoi trimite `JobResult(kind="radar", data=[RadarVideo...])`. Progresul (5, 40, 60, 85, 100) merge în Redis prin `report`.
- `match_pct` vine din metadate (`metadata.py`), apoi, pentru cel mult 10 videouri, din amprenta audio (`audio.py`). Videourile sub 30 % se scot. Reurcările se grupează și rămâne cea cu cele mai multe vizualizări.
- **Rezultatele salvate** (`fixtures/{track_id}.json`, liste de `RadarVideo`): worker-ul le întoarce când `YOUTUBE_API_KEY` lipsește, iar dacă YouTube cade sau cota e terminată, trece pe ele. Pentru demo: lași `YOUTUBE_API_KEY` gol și radarul întoarce videourile salvate pentru „Noapte pe A2” (`trk_noapte`), fără niciun apel YouTube. Dacă piesa e încărcată din nou și are alt id, rezultatele se caută după titlul normalizat (fără diacritice, litere mici) și primesc id-ul piesei noi.
- **Id-ul** unui `RadarVideo` e `rdr_` + 16 caractere hex din `sha256(track_id:youtube_id)`: același video găsit de două piese dă două rânduri, iar o scanare nouă a aceleiași piese îl regăsește.

## Biblioteci

- `yt-dlp`: descarcă doar 30 s din videourile de confirmat; e singurul instrument întreținut care mai merge cu YouTube. YouTube cere un motor JavaScript: dacă nu e Deno, radarul îi dă lui yt-dlp Node (`--js-runtimes node`), iar scripturile EJS le ia din `yt-dlp-ejs` sau, fără el, de pe GitHub (`--remote-components ejs:github`). Fără ele, YouTube răspunde 403.

- `anthropic`: clasificarea cu Claude Haiku (SDK-ul oficial).
- `redis`, `rq`: coada `radar` și progresul, ca la celelalte worker-e.
