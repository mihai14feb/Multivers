# infra/demo · bucla radar → lansare, cu pașaport semnat

**Responsabil:** Ana

Un singur script care arată tot drumul în circa un minut, pe API-ul care rulează deja:

1. radarul caută variantele neoficiale și alege tipul cu cele mai multe vizualizări (la „Noapte pe A2”: Sped Up);
2. API-ul pornește varianta oficială (o face worker-ul audio, real sau simulat);
3. pe ecran apare un cod QR: artistul îl scanează și aprobă de pe telefon; răspunsul e semnat ML-DSA-65;
4. pachetul de lansare iese cu manifestul semnat, iar scriptul verifică semnătura;
5. fiecare variantă aprobată primește un **pașaport**: un certificat semnat ML-DSA-65, cu hash-ul fișierului audio și aprobarea semnată a artistului;
6. codul QR al pașaportului deschide pe telefon verificarea: verde dacă e oficial și aprobat, roșu dacă s-a modificat ceva.

## Pornire

Cu API-ul, Redis și un worker pornite (de exemplu `scripts/worker_demo.py`), din rădăcina repo-ului:

```
uv pip install -e packages/pqcrypto segno
python infra/demo/bucla.py                     # bucla completă, apoi serverul rămâne pornit
python infra/demo/bucla.py server              # doar paginile, pentru pașapoartele deja emise
python infra/demo/bucla.py strica psp_…        # modifică pașaportul (--ce audio: fișierul audio)
python infra/demo/bucla.py repara psp_…        # pune originalele la loc
python infra/demo/bucla.py verifica data/lansari/rel_noapte/psp_….json
```

- Paginile pentru telefon sunt pe portul 3001 al laptopului (`--port` îl schimbă), la adresa din rețeaua locală. Telefonul trebuie să fie în același Wi-Fi. Portul 3000 rămâne al interfeței.
- Cu `--web http://<laptop>:3000`, codul QR de aprobare duce la pagina de aprobare din interfață (`apps/web`), nu la cea din acest script.
- Pagina de aprobare trimite răspunsul la API prin acest server, deci telefonul nu are nevoie de portul 8000.
- Rezultatul stă în `data/lansari/{release_id}/`: `pachet.zip`, pașapoartele `.json` și copiile audio verificate.
- `http://<laptop>:3001/` arată toate codurile QR, pentru ecranul mare.

## Biblioteci

- `segno`: codurile QR (SVG și în terminal). Pur Python, fără alte dependențe.
- `multivers_pqcrypto`: semnăturile ML-DSA-65 și pașapoartele.
