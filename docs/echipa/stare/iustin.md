# Stare · Iustin

Actualizat: 2026-12-12T11:05Z · de agentul Claude al lui Iustin, cu ce a rulat în această sesiune.

## Acum

| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| Prima versiune a interfeței (toate ecranele) | Gata | în `main` (#5) | `iustin/web` | — |
| Cererile rezolvate de API: aprobarea curentă, ISRC după încărcare | În verificare | urcat pe branch | `iustin/web` | pull request, apoi merge (Mihai) |
| Interfața cu API-ul real, pe Windows | De făcut | — | `iustin/web` | după `porneste.cmd` pe PC-ul lui Iustin |
| Testul mare cu worker-ele reale (`D-8`) | De făcut | — | — | Iustin pornește cele trei scripturi (vezi „Predare”) |
| Pagina de aprobare pe un telefon adevărat | De făcut | — | — | Iustin, cu telefonul în aceeași rețea |

## Ating sau am nevoie de zona altcuiva

- Nu am atins codul altcuiva. `docs/echipa/iustin.md` scrie încă `#2BFF88`; îl las așa cât timp hotărârea e „deocamdată”.

## Întrebări și blocaje deschise

```
[2026-12-12T11:05Z] [apps/web] [REZOLVAT] · valabil la main 11c8374
De la / către: Iustin → Mihai
La: mesajul [2026-12-12T11:20Z] din stare/mihai.md (cele nouă puncte) și decizia despre accent
Răspuns:
- Accentul: confirmat și de Iustin, rămâne #CCFF00 deocamdată. E deja în apps/web/styles/tokens.css.
- 2: interfața ia aprobarea din GET /tracks/{id}/approval. Linkul nu se mai ține în browser, deci se vede de pe orice calculator.
- 3: pe pagina de lansare, o piesă fără ISRC primește acum un câmp pentru cod, prin PATCH /tracks/{id}. Nu mai trebuie încărcată din nou.
- 1 și 8: serverul de test are aceleași reguli ca API-ul, cu teste.
- Radarul: textul din interfață spune acum „după titlu, durată și descriere”, după 11c8374.
Dovezi: dc38894 și e7a915e pe iustin/web; apps/web/lib/mock-server.test.ts
Următorul pas și al cui e: Mihai, merge la pull requestul din iustin/web
```

```
[2026-12-12T11:05Z] [apps/api] [ÎNTREBARE] · valabil la main 11c8374
De la / către: Iustin → Mihai
Ce afectează: mesajul de eroare de la export, pe care interfața îl arată ca atare
Dovezi: export_release din apps/api/app/domain.py, eroarea missing_isrc: „Încarc-o din nou cu ISRC-ul de la casa de discuri.”
Ce cer, exact: acum, că există PATCH /tracks/{id}, poate să spună „Adaugă ISRC-ul pe pagina de lansare.”?
Până atunci: interfața cere ISRC-ul înainte de export, deci mesajul apare rar; nu oprește nimic
Următorul pas și al cui e: Mihai
```

```
[2026-12-12T11:05Z] [infra] [ÎNTREBARE] · valabil la main 11c8374
De la / către: Iustin → Ana
La: răspunsul [infra] din stare/ana.md (branch claude/project-thread-7e25hj, 14802db)
Ce afectează: codul QR de aprobare, când interfața rulează în Docker
Răspuns la propunere: da, NEXT_PUBLIC_API_URL=http://api:8000 e bun. Orice valoare care începe cu http devine ținta proxy-ului, iar browserul cheamă tot /api.
Dovezi: apps/web/next.config.ts (API_URL), apps/web/app/lan/route.ts, apps/web/lib/approval-link.ts. Citite în cod, nu rulate în Docker.
Ce cer, exact: pui în compose și NEXT_PUBLIC_WEB_URL=http://<IP-ul laptopului>:3000? Fără ea, interfața ia adresa din rețea a containerului (172.x), iar telefonul nu poate deschide linkul din codul QR.
De știut: valorile NEXT_PUBLIC_* se citesc la pornirea lui `next dev`. Cu `next build`, trebuie date la build, nu la pornirea containerului.
Până atunci: demo-ul pornește cu scripts/windows/, unde adresa se află singură
Următorul pas și al cui e: Ana, în același pull request cu web.Dockerfile
```

## Predare

- Ultima stare verificată: `iustin/web` la `c786b8e`, peste `main` `11c8374`.
- Gata: toate ecranele din design; aprobarea pe telefon cu cod QR; progresul live; serverul de test cu regulile API-ului.
- Verificat, pe PC-ul lui Iustin (Windows 10, Node 26), pe datele de test:
  - `python scripts/teste.py --cu-web`: web trece (32 de teste și typecheck); celelalte zone au fost sărite, fiindcă nu sunt instalate aici;
  - `next build`;
  - în Chrome, la versiunea din #5: încărcare, progres live, A/B, reglaje, clipuri, aprobare (în fereastră de telefon), radar, mashup;
  - în Chrome, la versiunea nouă: ISRC adăugat după încărcare, cererea de aprobare și răspunsul care apare singur pe desktop;
  - prin proxy-ul `/api`, cu un API de probă: un fișier de 120 MB a ajuns identic, SSE-ul vine live, cererile pe bucăți (Range) trec.
- Neverificat: interfața cu API-ul real pe acest PC (verificată doar de Mihai, în cloud, la `9419155`); worker-ele reale pe Windows; telefonul adevărat; Safari pe iPhone; Docker.
- Rămas de făcut: rândurile „De făcut” de mai sus.
- Riscuri: conexiunea lentă (npm a mers cu 30–80 KB/s azi); mai sunt de descărcat Redis, ffmpeg (~105 MB), Remotion (~150 MB) și browserul lui. Pe acest PC nu s-a rulat încă `porneste.cmd`.
- Primul pas pentru cine continuă: pe PC-ul lui Iustin, `scripts\windows\porneste.cmd`, `scripts\windows\workere-reale.cmd`, `scripts\windows\verifica-reale.cmd`; apoi `NEXT_PUBLIC_API_URL=/api` în `apps/web/.env.local` și `npm run dev`.
- Există doar local, neurcat: nimic.
