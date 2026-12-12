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
- **Căutarea fără cotă (`search_deep`):** pe lângă căutările prin API, radarul caută și prin yt-dlp (`ytsearchN:`), care nu cere cheie și nu consumă cotă. Sunt 30 de sufixe (și în rusă, turcă, spaniolă), fiecare cu titlul și cu „artist titlu”, câte 100 de rezultate. Rezultatele se țin în aceeași memorie, 7 zile. O căutare eșuată nu oprește scanarea; după 4 eșecuri la rând nu se mai pornesc altele. Setări: `MULTIVERS_RADAR_YTDLP=0` o oprește, `MULTIVERS_RADAR_YTDLP_REZULTATE` (implicit 100) e numărul de rezultate pe căutare, `MULTIVERS_RADAR_YTDLP_FIRE` (implicit 4) câte căutări merg deodată.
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

## speed.py

Găsește exact cu cât a fost schimbată o variantă, ca amprenta să o recunoască. Chromaprint cere viteza nimerită la ~0,25 %: la 0,5 % greșeală scorul scade de la ~90 % la ~40 %, deci grila din 5 în 5 % din `RATES` rata aproape orice nightcore sau slowed real.

- `pitch_candidates(spectrul_masterului, spectrul_bucății)`: raportul de înălțime, din corelația spectrelor medii pe o axă logaritmică de frecvențe (5 cenți pe pas; o schimbare de înălțime e o deplasare pe axă). Precizie ~0,2 %.
- `best_match(referință, fișier, viteza_din_durată)`: scorul Chromaprint cel mai bun și perechea (înălțime, tempo) la care a ieșit. Pași: (1) reeșantionare, tempo = înălțime, ±0,6 % din 0,2 în 0,2 %; (2) sub 70 %: tempo separat de înălțime, ±9 % în jurul vitezei din durată, apoi o șlefuire; (3) sub 35 %: celelalte înălțimi posibile și orice tempo între 0,55 și 1,65.
- `match.fingerprints(fișier, start, durată, perechi)`: amprentele tuturor perechilor cu o singură pornire de ffmpeg (`asplit`); `match.best_alignment` e acum în numpy. Pe laptopul de demo, pornirea lui ffmpeg costa mai mult decât amprenta.
- Măsurat pe 27 de bucăți reale ale „Rampampam” (Minelli), descărcate de radar pe laptopul de demo:

  | | Înainte (grila) | Acum |
  | --- | --- | --- |
  | Variante ale aceleiași înregistrări, confirmate | 4 din 17 | 15 din 17 (43–89 %) |
  | Alte înregistrări cu același titlu (remixurile KEAN DYSSO și ERS, versiunea VIZE), 9 bucăți | 0–32 % | 0–32 % |

  Înălțimea estimată a fost cea bună la toate. Șase dintre cele 15 aveau tempo-ul schimbat separat de înălțime (de pildă înălțime +8 %, tempo −8 %), cum fac cei care vor să scape de Content ID. Neconfirmate au rămas două: un slowed cu efecte grele peste (31 %) și un nightcore (22 %).

## audio.py

Decizia lui Mihai (stare/mihai.md, 14:45Z): radarul confirmă variantele după sunet. Mihai știe că descărcarea încalcă termenii YouTube și își asumă riscul pentru concurs.
- Doar videourile rămase după potrivirea pe titlu, durată și descriere, cel mult 10, în ordinea scorului.
- Din fiecare, doar 30 s (`yt-dlp --download-sections`), după primele 30 s când videoul e destul de lung, în `data/radar/audio/` (ignorat de git; un clip descărcat se refolosește).
- 6 bucăți în lucru deodată și 60 s pentru toată confirmarea; ce nu e gata până atunci rămâne pe metadate la această scanare. O descărcare deja începută mai are 45 s (`GRACE_SEC`) să se termine în fundal, iar scorul ei îl vede scanarea următoare: YouTube dă bucata cam la viteza de redare, deci una oprită la limită ar fi luată mereu de la zero.
- Scorul după sunet vine din `speed.best_match` (înălțimea din spectru, apoi Chromaprint); viteza din durată e doar un indiciu de tempo.
- Ce face scorul după sunet (`final_pct`, `other_recording`):
  - de la 40 % în sus (`AUDIO_MIN_PCT`): „confirmat după sunet”, `match_pct` între 90 și 100 % (niciodată sub estimarea din metadate);
  - între 10 și 40 %: rămâne în listă, cu scor scăzut, `70 % sunet + 30 % metadate`;
  - sub 10 % (`AUDIO_OTHER_PCT`), după ce s-a încercat orice înălțime și orice tempo: altă înregistrare cu același titlu, iese din listă;
  - neascultat: rămâne estimarea din metadate. Sub 30 % (`MIN_PCT`) se scot, ca înainte.
- Scorurile după sunet se păstrează în `data/radar/audio/scoruri.json` (pe master și pe `SCORE_VERSION`) și se scriu pe loc, pe măsură ce se calculează: o scanare nouă nu le mai calculează, iar una oprită de limita de timp nu le pierde.
- Dacă lipsește yt-dlp sau Chromaprint, masterul nu se poate citi sau descărcarea pică, scanarea se termină normal, pe metadate.
- Testele nu ating rețeaua: descărcarea e simulată (`tests/conftest.py` o blochează în toate testele, în afară de cele marcate `descarcari`).

## asculta.py · ascultătorul continuu

```
python -m multivers_radar.asculta trk_2d80dc925ac6
python -m multivers_radar.asculta trk_2d80dc925ac6 --fire 6 --la-fiecare 20 --cel-mult 50
python -m multivers_radar.asculta trk_2d80dc925ac6 --fara-scanari   # pe API-ul de la demo: doar scorurile, fără job-uri noi
```

- Ia piesa și lista din API (`GET /tracks/{id}`, `GET /radar?track_id=…`; adresa din `MULTIVERS_API_URL`, altfel `NEXT_PUBLIC_API_URL`, altfel `http://localhost:8000`) și ascultă toate videourile neascultate, fără limita de 60 s a scanării: întâi ce e deja descărcat, apoi după potrivire și vizualizări.
- `--fire` videouri deodată (implicit `MULTIVERS_RADAR_FIRE`, 6). Fiecare scor se scrie pe loc în `scoruri.json`, deci oprit cu Ctrl+C se reia de unde a rămas. La fiecare `--la-fiecare` videouri ascultate cere o scanare nouă (`POST /tracks/{id}/radar/scan`): scanarea citește scorurile și interfața vede progresul.
- Același fel de a asculta ca scanarea (`audio.confirm_one`), deci scorurile se potrivesc.

### Dovada, referințele, a doua bucată (în `audio.py`, folosite și de scanare)

- **Viteza și înălțimea:** perechea găsită de `speed.best_match` ajunge în `audio_speed` (tempo) și `audio_pitch` (înălțime), ca rapoarte față de original. În `scoruri.json`, lângă scor: `"<youtube_id>:<etichetă>": 61.2` rămâne număr, iar `"<youtube_id>:<etichetă>:dovada": {"pitch", "tempo", "ref", "bucata"}`. Scorurile vechi, fără dovadă, se refac de ascultător din bucata deja descărcată.
- **Mai multe înregistrări de referință:** masterul, plus fiecare fișier audio din `data/radar/referinte/<track_id>/` (remixurile oficiale). Un video se compară cu toate și se leagă de cea cu care seamănă (`ref` în dovadă). Eticheta scorurilor se face din toate referințele: când adaugi un remix, toate videourile se ascultă din nou (din bucățile de pe disc, fără descărcări).
- **A doua bucată:** un scor între 10 și 40 (nesigur) cere încă 30 s din alt loc al videoului (pe la 55 % din durată, fără să se suprapună cu prima), în `data/radar/audio/a-doua/`; rămâne scorul mai bun. Pragurile nu s-au schimbat.
- Verificat în cloud (Linux, Python 3.12): testele (`tests/test_asculta.py`), plus o probă cu API-ul real, Redis și cele 235 de videouri din `scripts/radar_date_reale.py`, cu un master sintetic și descărcarea simulată (YouTube nu se poate descărca din cloud). Neverificat: descărcări reale și timpul pe laptopul de demo (ținta: 170 de videouri în sub o oră).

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
- `match_pct` vine din metadate (`metadata.py`), apoi din sunet (`audio.py`): tot ce e deja descărcat și cel mult 10 videouri noi la fiecare scanare. Videourile sub 30 % și cele care sunt altă înregistrare se scot; pasul final spune câte sunt confirmate și câte scoase. Reurcările se grupează și rămâne cea cu cele mai multe vizualizări.
- **Rezultatele salvate** (`fixtures/{track_id}.json`, liste de `RadarVideo`): worker-ul le întoarce când `YOUTUBE_API_KEY` lipsește, iar dacă YouTube cade sau cota e terminată, trece pe ele. Pentru demo: lași `YOUTUBE_API_KEY` gol și radarul întoarce videourile salvate pentru „Noapte pe A2” (`trk_noapte`), fără niciun apel YouTube. Dacă piesa e încărcată din nou și are alt id, rezultatele se caută după titlul normalizat (fără diacritice, litere mici) și primesc id-ul piesei noi.
- **Id-ul** unui `RadarVideo` e `rdr_` + 16 caractere hex din `sha256(track_id:youtube_id)`: același video găsit de două piese dă două rânduri, iar o scanare nouă a aceleiași piese îl regăsește.

## Biblioteci

- `yt-dlp`: descarcă doar 30 s din videourile de confirmat; e singurul instrument întreținut care mai merge cu YouTube. YouTube cere un motor JavaScript: dacă nu e Deno, radarul îi dă lui yt-dlp Node (`--js-runtimes node`), iar scripturile EJS le ia din `yt-dlp-ejs` sau, fără el, de pe GitHub (`--remote-components ejs:github`). Fără ele, YouTube răspunde 403.

- `numpy`: spectrul mediu al masterului și al bucăților (FFT) pentru estimarea înălțimii și compararea rapidă a amprentelor. E deja instalat de worker-ul audio.
- `anthropic`: clasificarea cu Claude Haiku (SDK-ul oficial).
- `redis`, `rq`: coada `radar` și progresul, ca la celelalte worker-e.
