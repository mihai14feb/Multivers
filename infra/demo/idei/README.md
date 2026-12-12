# infra/demo/idei · ideile de încercat

**Responsabil:** Ana · de probă: dacă o idee nu place, se șterge fără să atingă restul.

Un server separat (portul 3002), cu cinci pagini. Logica e în `workers/radar/multivers_radar/idei.py`, cu teste în `workers/radar/tests/test_idei.py`.

| Pagina | Ce face |
| --- | --- |
| `/` Catalog | toate piesele, ordonate după „aur”: vizualizările neoficiale ale variantelor fără variantă oficială |
| `/studio` | un click face toate variantele oficiale; după aprobarea semnată de pe telefon, fiecare primește pașaport cu QR |
| `/alerte` | „Nightcore +300 % azi, lansăm?”, cu butoanele Aprobă lansarea / Ignoră alerta; codul QR o deschide pe telefon |
| `/calendar` | lansările (vinerea, după cerere) și clipurile (zilnic, 19:00 și 21:00); se descarcă `.ics` |
| `/content-id` | reurcările și variantele găsite de radar, de revendicat; butonul trimite `claim` la API; se descarcă CSV |

## Pornire

```
uv pip install -e packages/contracts -e workers/radar -e packages/pqcrypto segno
# sau, pe Windows, în .venv: .venv\Scripts\python -m pip install -e packages\contracts -e workers\radar -e packages\pqcrypto segno
python infra/demo/idei/server.py                 # API-ul dacă răspunde, altfel datele demo
python infra/demo/idei/server.py --sursa demo    # tot catalogul demo, fără API
```

- Datele demo sunt în `demo.json`: radarul pe cele 6 piese din `packages/contracts/mocks/tracks.json` și vizualizările „de ieri”. Sus pe pagină scrie mereu ce date vezi: „API live” sau „date demo”.
- Cu API-ul pornit, alertele compară cu instantaneul radarului din ziua precedentă (`data/idei/istoric/`); până există unul, cu vizualizările de ieri din `demo.json` (pagina o spune).
- Deciziile din alerte și revendicările din modul demo se țin în `data/idei/decizii.json`.
- Studioul cere API-ul și un worker pe coada audio. Pașapoartele ies în `data/lansari/`, ca la `bucla.py`, și se văd și pe portul 3001.
- Stilurile vin din `apps/web/styles/tokens.css` și `bento.css` (fundalul, fontul Sora, radarul), servite de server, fără culori noi.
- Mișcarea e în `idei.js` și `idei.css`: rândurile intră pe rând, barele se umplu, numerele cresc, taburile trec cu View Transitions. Butoanele trimit fără reîncărcare, iar paginile cu API live se actualizează singure (studioul la 1,2 s cât lucrează worker-ul). Cu „reduce motion” din sistem, animațiile se opresc.

## Ce lipsește

- Nightcore și 8D nu sunt tipuri în contract (`VariantType`), deci studioul nu le poate face; apar ca „lipsește din contract”. Cererea către Mihai e în `docs/echipa/stare/ana.md`.
- Orele clipurilor sunt implicite: radarul nu știe încă ora la care a fost publicat un video.

## Cum le scoți

Ștergi folderul `infra/demo/idei/`, `workers/radar/multivers_radar/idei.py` și `workers/radar/tests/test_idei.py`. Nimic altceva nu depinde de ele.
