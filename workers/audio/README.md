# workers/audio · variantele audio

**Responsabil:** Mihai · Python 3.12. Consumă cozile `gpu` (separarea pistelor) și `audio` (analiză, variante, mashup).

```
workers/audio/
├── multivers_audio/
│   ├── audio_io.py   WAV și FLAC din și în octeți, totul stereo la 44,1 kHz
│   ├── analyze.py    tempo, tonalitate, durată
│   ├── separate.py   voce și instrumental: placa video, procesor sau fără model
│   ├── models.py     modelele de separare: unde stau și descărcarea cu reluare
│   ├── variants.py   sped up, slowed + reverb, bass boost, acapella, karaoke
│   ├── mashup.py     două piese pe același tempo, aceeași tonalitate și aceleași bătăi
│   ├── master.py     mastering la −14 LUFS, vârf sub −1 dBTP
│   ├── synth.py      piesă sintetică pentru teste și pentru proba de viteză
│   ├── worker.py     job-urile din contract: analyze, separate, render_variant, render_mashup
│   └── __main__.py   comenzile de mai jos
└── tests/
```

**Primește** job-urile din `packages/contracts` (`AnalyzeJob`, `SeparateJob`, `VariantJob`, `MashupJob`).
**Scrie** în stocare pistele (`tracks/{id}/stems/`) și variantele (`variant.audio_key`), și raportează prin `report()`
tempo, tonalitate, durată, LUFS.

## Instalare

Din rădăcina repo-ului, în `.venv`-ul comun. Pe Windows face totul `scripts\windows\workere-reale.cmd`.

```
uv pip install -e packages/contracts -e "workers/audio[dev]"           # analiză, variante, mashup, teste
uv pip install --torch-backend auto -e "workers/audio[sep]"           # + separarea cu model
```

`--torch-backend auto` alege singur PyTorch-ul potrivit: cu CUDA dacă găsește o placă NVIDIA cu driver destul de nou
(descărcare de vreo 2,5 GB), altfel varianta pentru procesor. Fără acest pas, pe Windows se instalează mereu varianta
pentru procesor. Separarea cu model are nevoie și de `ffmpeg` în PATH.

## Comenzi

```
python -m multivers_audio verifica           # ce placă vede, ce treaptă a ales, cât de repede separă
python -m multivers_audio modele             # descarcă modelul potrivit calculatorului (--toate pentru amândouă)
python -m multivers_audio worker             # worker-ul pe gpu și audio (--cozi gpu sau --cozi audio pentru unul singur)
python -m multivers_audio separa piesa.wav   # separă un fișier de pe disc, ca să asculți rezultatul
```

Rulează `verifica` înaintea unui demo: spune pe ce motor va merge separarea și cât durează o piesă de 3 minute.

## Separarea pistelor

| Motor | Model | Când |
| --- | --- | --- |
| `gpu` | BS-RoFormer (`model_bs_roformer_ep_317_sdr_12.9755.ckpt`, 639 MB) | placă NVIDIA cu PyTorch CUDA |
| `cpu` | MDX-Net Voc FT (`UVR-MDX-NET-Voc_FT.onnx`, 64 MB) | fără placă video |
| `simplu` | fără model: centrul imaginii stereo, între 150 Hz și 7 kHz | doar ca să nu se oprească drumul |

`MULTIVERS_SEPARARE=auto` (implicit) ia cel mai bun motor care pornește și scrie în fereastra worker-ului de ce n-au
mers cele de deasupra. `gpu` și `cpu` nu acceptă altceva: job-ul eșuează cu mesaj dacă motorul cerut nu pornește.
Instrumentalul e mereu piesa minus vocea, deci cele două piste adunate dau exact masterul.

**Alegerea treptei pe placa video.** La pornire, worker-ul face o probă de 12 secunde pe placa din calculator și
urcă o scară, de la cea mai bună calitate la cea mai puțină memorie:

1. precizia: `fp16` (jumătate de precizie, jumătate din memorie) → `autocast` → `fp32`;
2. fereastra modelului: 8 s (cum a fost antrenat) → 4 s → 2,5 s.

O treaptă cade dacă dă eroare, dacă ocupă peste 93 % din memoria plăcii (pe Windows driverul mută restul pe RAM,
fără eroare, și totul se târăște) sau dacă merge sub de 1,5 ori timpul real, semn că tocmai asta s-a întâmplat. O cădere din cauza memoriei sare direct
la fereastra mai scurtă. Treapta aleasă se ține minte în `data/modele/treapta.json`, pe placă și versiune de PyTorch,
ca repornirea să dureze cât încărcarea modelului. Dacă placa cedează la o piesă adevărată, job-ul e reluat pe o
fereastră mai scurtă, apoi pe procesor; nu se pierde.

Alte lucruri făcute pentru viteză: modelul stă încărcat între job-uri (worker-ul e `SimpleWorker`, un singur proces),
`cudnn.benchmark` și TF32 sunt pornite, ferestrele se suprapun de 2 ori în loc de 4, iar pistele unui master deja
separat se iau din stocare (`cache/stems/`), după SHA-256-ul fișierului.

**Măsurat** (sandbox Linux, 2 nuclee, fără placă video):

| Ce | Rezultat |
| --- | --- |
| MDX-Net Voc FT pe procesor | 0,4 × timpul real (o piesă de 3 minute: 7–8 minute pe 2 nuclee) |
| BS-RoFormer pe procesor | 0,09 × timpul real (doar ca probă că drumul modelului merge) |
| Memoria BS-RoFormer în `fp32`, pe lângă model | 0,77 GB cu ferestre de 8 s; 0,24 GB cu ferestre de 4 s |

Din memoria măsurată, treapta de sus ar trebui să încapă și pe o placă de 4 GB. **Pe placă video nu a rulat încă
nimic**: scara e acoperită de teste cu rezultate date, nu cu CUDA adevărat. Prima rulare reală e testul de pe
calculatorul lui Iustin.

## Variantele

Efectele, în ordine: tempo și înălțime (independent, cu Rubber Band), bas (raft sub 120 Hz), reverb (cu coadă de
până la 3 s), apoi mastering. Acapella pleacă de la pista de voce, karaoke de la instrumental, restul de la master.

## Mashup

Piesa B e adusă la tempo-ul piesei A (85 și 170 BPM sunt același ritm, deci nu se întinde degeaba) și transpusă în
tonalitatea lui A sau în relativa ei, cu cel mult 6 semitonuri. Bătăile se aliniază după tobe, cu pas de 6 ms.

- `vocals_a_instrumental_b`: vocea lui A peste un fundal care pleacă de la instrumentalul lui A și ajunge, în
  `transition_bars` măsuri, la instrumentalul lui B.
- `alternate_choruses`: refrenul lui A, al lui B, iar A, iar B, câte `transition_bars` măsuri fiecare. „Refren”
  înseamnă aici cea mai puternică bucată care începe pe măsură.

Merge pe muzică produsă pe grilă (tempo constant). Pe o înregistrare live, bătăile se despart pe parcurs.

## Variabile de mediu

| Variabilă | Implicit | Ce face |
| --- | --- | --- |
| `MULTIVERS_SEPARARE` | `auto` | motorul: `auto`, `gpu`, `cpu`, `simplu` |
| `MULTIVERS_SEPARARE_OVERLAP` | `2` | suprapunerea ferestrelor pe placa video, 2–8; 4 e mai curat și de două ori mai lent |
| `MULTIVERS_SEPARARE_TREAPTA` | — | fixează treapta, fără probă: `fp16`, `autocast:401`, `fp32:256` |
| `MULTIVERS_SEPARARE_CACHE` | `1` | `0` separă din nou și un master deja văzut |
| `MULTIVERS_MODELE` | `data/modele` | folderul modelelor |

`REDIS_URL` și stocarea sunt cele din contract.

## Biblioteci

| Bibliotecă | De ce |
| --- | --- |
| `numpy`, `scipy` | calculul pe eșantioane; filtrul separării simple, măsurarea vârfului adevărat |
| `soundfile` | citește și scrie WAV și FLAC direct din octeți, fără fișiere temporare |
| `librosa` | bătăile, profilul notelor pentru tonalitate, reeșantionarea |
| `pyloudnorm` | volumul în LUFS după ITU-R BS.1770, cel folosit de platformele de streaming |
| `pedalboard` | Rubber Band (tempo și înălțime separat), reverb, raft de bas și limitator cu vârf adevărat, într-un singur pachet cu roți pentru Windows |
| `audio-separator` (opțional, `[sep]`) | rulează BS-RoFormer și MDX-Net cu aceeași interfață și primește audio din memorie |
| `audioread` (opțional, `[sep]`) | `audio-separator` îl importă, dar nu îl cere la instalare |
| `torch` (instalat separat) | modelul de separare; varianta cu CUDA se alege după calculator |
| `fakeredis` (doar teste) | job-urile se testează fără un server Redis pornit |

## Teste

```
cd workers/audio && python -m pytest -q
```

Testele nu ating rețeaua și nu încarcă niciun model. `MULTIVERS_TEST_MODEL=1` pornește și testul cu modelul
adevărat de procesor, dacă e descărcat.
