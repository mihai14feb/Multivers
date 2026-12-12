# workers/radar · variantele neoficiale

**Responsabil:** Ana (Claude, contul 1) · YouTube Data API (cam 100 de căutări pe zi), Chromaprint, Claude Haiku pentru clasificare

```
workers/radar/
├── multivers_radar/
│   ├── search.py      căutări YouTube pe titlu + „sped up”, „slowed”, „nightcore” etc.
│   ├── match.py       amprentă Chromaprint, scor de potrivire, deduplicare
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
- **Memoria:** totul se salvează în `data/radar/youtube_cache.sqlite` (ignorat de git). O căutare se refolosește 7 zile, vizualizările 24 de ore. Același titlu scris cu altă literă mare nu mai costă nimic.
- **Cota:** 10.000 de unități pe zi; o căutare costă 100, statisticile 1. Unitățile consumate se țin în aceeași bază. Când nu mai încape o căutare, sufixul se sare și apare în `SearchReport.skipped`. Cota se reface la miezul nopții, ora Pacificului (10:00 la noi).
- Cheia vine din `YOUTUBE_API_KEY`.
- Fără biblioteci noi: HTTP cu `urllib`, memoria cu `sqlite3`, ambele din Python.

Testele (`tests/test_search.py`) folosesc răspunsuri YouTube salvate în `tests/youtube` și nu ating rețeaua:
```
cd workers/radar && uv run --with pytest --no-project python -m pytest
```

## match.py

- `fingerprint(fișier, start_sec, length_sec, rate)`: amprenta Chromaprint, calculată de `ffmpeg` (formatul `chromaprint`, brut). Merge pe orice fișier audio sau video.
- `match_pct(amprenta_piesei, fișier)`: scorul de potrivire 0–100 % și viteza la care s-a potrivit. Pentru sped up, nightcore și slowed, încearcă vitezele din `RATES` (0,75–1,35) și inversează schimbarea de viteză înainte de amprentă, altfel Chromaprint nu le recunoaște.
- `dedupe(amprente, vizualizări)`: grupează videourile reurcate (potrivire ≥ 85 %) și îl păstrează pe cel cu cele mai multe vizualizări.
- Scara: 0 % înseamnă cât de asemănătoare sunt două piese fără legătură (`RANDOM_SIMILARITY = 0.65` din biți), 100 % înseamnă identic. Pragurile sunt calibrate pe audio sintetic; le ajustăm pe videouri reale.
- Fără biblioteci Python noi. Cere `ffmpeg` instalat (are Chromaprint inclus).
