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
