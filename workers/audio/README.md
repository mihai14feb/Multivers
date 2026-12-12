# workers/audio · variantele audio

**Responsabil:** Mihai (GPT) · Python: audio-separator (BS-RoFormer / Demucs), librosa, Essentia, pyloudnorm, pedalboard, Rubber Band, ffmpeg, WhisperX

Funcții pure, fiecare cu testul ei. Worker-ul doar le apelează din coadă.

```
workers/audio/
├── multivers_audio/
│   ├── analyze.py    tempo, tonalitate, durată
│   ├── separate.py   piste: voce, instrumental (coada gpu)
│   ├── variants.py   sped up, slowed + reverb, bass boost, acapella, karaoke
│   ├── mashup.py     aliniere pe tempo și tonalitate
│   ├── master.py     mastering la −14 LUFS
│   ├── lyrics.py     versuri sincronizate pentru karaoke
│   └── worker.py     consumă cozile gpu și audio
└── tests/
```

**Primește:** id-ul piesei și varianta cerută, cu parametrii (tempo %, reverb %, înălțime).
**Trimite:** fișierul variantei în stocare (`put_bytes`), plus BPM, LUFS și durata, după contract.

Ordinea de prioritate: sped up → slowed + reverb → acapella → restul.
