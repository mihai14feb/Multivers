# Radar · probă controlată pe „Rampampam” de Minelli

**6 din 6 fragmente confirmate** prin amprenta audio a aceluiași master. Pragul de confirmare este 40 %. Sub 10 % Radarul respinge fragmentul. Între praguri rezultatul rămâne incert.

Toate fragmentele provin din aceeași înregistrare. Proba măsoară recunoașterea după transformări controlate. Rata de alarme false și rezultatele pe încărcări YouTube necesită evaluări separate. Aceste fragmente nu intră în cifrele Radarului sau în verdictele de ascultare directă.

## Rezultate

Pentru tempo și înălțime, prima valoare este factorul aplicat și a doua este estimarea Radarului. Erorile sunt absolute. Un semiton are 100 de cenți. Timpul pe rând măsoară doar identificarea.

| Transformare | Start (s) | Tempo | Înălțime | Eroare tempo | Eroare (cenți) | Scor brut | Verdict | Timp (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Recodare simplă | 7 | 1,0000 / 0,9989 | 1,0000 / 0,9989 | 0,11 % | 2,0 | 82,0 % | confirmat | 1,39 |
| Accelerare | 33 | 1,1730 / 1,1709 | 1,1730 / 1,1709 | 0,18 % | 3,1 | 80,4 % | confirmat | 4,20 |
| Încetinire cu ecouri scurte | 65 | 0,8370 / 0,8361 | 0,8370 / 0,8361 | 0,11 % | 1,9 | 54,0 % | confirmat | 26,82 |
| Bas accentuat | 89 | 1,0000 / 0,9997 | 1,0000 / 0,9997 | 0,03 % | 0,5 | 54,3 % | confirmat | 2,81 |
| Tempo crescut, ton păstrat | 116 | 1,1270 / 1,1276 | 1,0000 / 0,9998 | 0,05 % | 0,4 | 48,9 % | confirmat | 13,17 |
| Ton ridicat, tempo păstrat | 151 | 1,0000 / 0,9977 | 1,0595 / 1,0590 | 0,23 % | 0,8 | 71,1 % | confirmat | 3,49 |

## Reproducere

Din rădăcina proiectului, cu mediul Radar activ și FFmpeg cu Chromaprint și libopus instalat, rulează `python scripts/radar/proba.py`. Fișierul local este `data/rampampam/Minelli - Rampampam.flac`.

- Windows 10, Python 3.12.16, FFmpeg 8.1-full_build-www.gyan.dev, amprenta `v2:56e1f539c43c`.
- Fragmente de 24 s, generate pe rând în directorul temporar, recodate WebM Opus stereo la 64 kb/s. Ecourile scurte simulează reverberația prin întârzieri de 33, 59 și 91 ms. Basul crește cu 9 dB la 95 Hz.
- `reference_file` folosește piesa integrală. `best_match` primește doar referința și fragmentul, fără indicii despre viteză, poziție ori titlu.
- Pregătirea masterului a durat 2,18 s. Durata totală cu generarea fragmentelor și identificarea lor a fost de 59,96 s.
