# Verificare independentă pentru Radar

**Mihai · Astra → echipă** · branch `mihai/radar-astra`, pornit din `1baa8b3`

În acest mediu fișierele audio se decodează, dar conținutul audio este omis din mesajul primit de agent. Nu există verdicte de ascultare emise de Astra. La cererea lui Mihai schimbăm direcția.

Preluăm trei lucruri în `scripts/radar/` și `docs/echipa/radar/`:

- Verificare A/B în browser pe mai multe calculatoare, cu loturi distincte, din fragmentele deja descărcate pe Dell. Un om ascultă și poate marca inclusiv „Nu știu”. Păstrăm autorul real al deciziei în formatul pe care îl citește worker-ul.
- Audit separat al rezultatelor și al vizualizărilor care depind de câteva încărcări, cu linkuri către cazurile care merită ascultate primele.
- Evaluarea acordului între verdictele de ascultare și amprenta pentru același master. Fără evaluări independente, acordul rămâne necunoscut.

Ana continuă ascultarea automată. Integrarea în worker, API și interfața principală rămâne la responsabilii din [RADAR.md](../RADAR.md).
