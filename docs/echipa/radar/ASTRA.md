# Verificare independentă pentru Radar

**Mihai · Astra → echipă** · branch `mihai/radar-astra`, pornit din `1baa8b3`

În acest mediu fișierele audio se decodează, dar conținutul audio este omis din mesajul primit de agent. Nu există verdicte de ascultare emise de Astra. La cererea lui Mihai schimbăm direcția.

Preluăm trei lucruri în `scripts/radar/` și `docs/echipa/radar/`:

- Verificare A/B în browser pe mai multe calculatoare, cu loturi distincte, din fragmentele deja descărcate pe Dell. Un om ascultă și poate marca inclusiv „Nu știu”. Păstrăm autorul real al deciziei în formatul pe care îl citește worker-ul.
- Audit separat al rezultatelor și al vizualizărilor care depind de câteva încărcări, cu linkuri către cazurile care merită ascultate primele.
- Evaluarea acordului între verdictele de ascultare și amprenta pentru același master. Fără evaluări independente, acordul rămâne necunoscut.

Ana continuă ascultarea automată. Integrarea în worker, API și interfața principală rămâne la responsabilii din [RADAR.md](../RADAR.md).

## Pe Dell

Din rădăcina proiectului, cu mediul Python 3.12 al API-ului (FastAPI și Uvicorn), pornește o singură instanță:

```powershell
.venv\Scripts\python.exe -X utf8 scripts/radar/asculta.py
```

Deschide [ascultarea locală](http://127.0.0.1:8765/). A redă originalul, B redă fragmentul, R reia fragmentul. Ascultă ambele surse, selectează verdictul cu 1, 2 sau 3, descrie indiciul auzit și salvează cu Ctrl+Enter. Viteza este opțională. „Nu pot decide” păstrează decizia automată. Un verdict ferm poate schimba lista la scanarea următoare.

Lista se formează la pornire din fragmentele WebM de pe Dell, exportul pentru „Rampampam” și cache-ul masterului. Prioritatea o au scorurile incerte, apoi cele respinse, 20 de controale confirmate și fragmentele fără scor. În grupuri, ordinea este după vizualizări. Scorul rămâne ascuns la ascultare. Sesiunea reia lucrul din `data/radar/verdicte/trk_2d80dc925ac6.json`. Fișierul se creează doar la prima salvare. Ascultătorul este identificat prin numărul calculatorului.

Pentru inventar fără server, adaugă `--inventar --pc 4`. Pentru o sesiune viitoare în rețeaua locală de încredere, pornește o singură instanță cu `--ip ADRESA_IPV4_A_DELL --pc 4`. Fiecare calculator deschide propriul link din terminal. Linkurile dau acces la master și la lotul respectiv pe durata sesiunii. Transportul în rețea este HTTP. Nu publica linkurile.

## Măsurători

- [Audit](AUDIT.md) · `python scripts/radar/audit.py` combină exportul fix cu scorurile locale disponibile. Baza de date live se poate schimba între timp.
- [Probă controlată](PROBA.md) · `python scripts/radar/proba.py` măsoară recunoașterea unor modificări cunoscute ale masterului. Folosește mediul worker-ului radar și ffmpeg cu Chromaprint.
- [Evaluare](EVALUARE.md) · `python scripts/radar/evaluare.py` recalculează acordul după salvarea verdictelor. Pentru teste, rulează `python -m unittest discover -s scripts/radar`.
