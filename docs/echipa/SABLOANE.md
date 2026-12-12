# Șabloane

Copiezi, completezi doar câmpurile de care ai nevoie și ștergi restul. Datele se scriu `AAAA-LL-ZZ`, orele în UTC (`date -u +%Y-%m-%dT%H:%MZ`).

## Mesaj scurt: întrebare, blocaj, verificare, decizie, predare

```
[2026-12-12T10:30Z] [zona sau lucrarea] [ÎNTREBARE | BLOCAT | VERIFICARE | DECIZIE | PREDARE | REZOLVAT]
De la / către: Andrei → Mihai
Ce afectează: workers/video/render, pasul „clip” din demo
Dovezi: branch, fișier, test sau mesajul de eroare
Ce cer, exact: o singură cerere, la care se poate răspunde cu da, nu sau o valoare
Până atunci: cum merg mai departe fără răspuns
Următorul pas și al cui e:
```

**Cum se închide:** cel întrebat răspunde pe canalul echipei sau în pull request. Cel care a întrebat trece răspunsul în fișierul lui din `stare/`, schimbă eticheta în `REZOLVAT` și scrie cine a hotărât. Dacă răspunsul schimbă ceva pentru toți, se adaugă o intrare în [SCHIMBARI.md](SCHIMBARI.md). O cerere de decizie rămâne cerere până răspunde cine are autoritatea.

## Fișierul de stare al unui om (`stare/<nume>.md`)

```
# Stare · <Nume>

Actualizat: <data și ora UTC> · de <om sau agentul lui>

## Acum
| Lucrare | Stare | Unde a ajuns | Branch | Următorul pas |
| --- | --- | --- | --- | --- |
| <rezultatul urmărit> | De făcut / În lucru / În verificare / Gata (+ Blocat) | local / urcat pe branch / în main / verificat cap-coadă | <branch> | <un pas concret> |

## Ating sau am nevoie de zona altcuiva
- <fișier, câmp din contract sau coadă> · <ce și de ce> · <cui i-am spus>

## Întrebări și blocaje deschise
<mesaje după formatul scurt; cele rezolvate rămân, marcate REZOLVAT>

## Predare
- Ultima stare verificată: <commit sau „local, neurcat”>
- Gata:
- Verificat (ce, pe ce sistem, cu ce servicii reale sau simulate):
- Neverificat:
- Rămas de făcut:
- Riscuri:
- Primul pas pentru cine continuă:
- Există doar local, neurcat:
```

## Intrare în SCHIMBARI.md

```
### <data> · <ce s-a schimbat, pe scurt>

- **Ce s-a schimbat:**
- **De ce:**
- **Pe cine afectează:**
- **Ce ai de făcut:**
- **Cum a fost verificat:**
- **Unde e:** <fișiere; local / urcat pe branch / în main>
- **Cum se întoarce:**
- **Decis de:** <doar pentru decizii; cine a acceptat>
- **Înlocuiește / Înlocuită de:** <doar dacă e cazul>
```

## Descrierea unui pull request

```
Ce face:
Zone atinse:
Depinde de (alt branch, altă schimbare) și ordinea de merge:
Cum verifici: <comenzi>
Verificat pe: <sistem, servicii reale sau simulate>
Neverificat:
Cum se întoarce:
```

## Prompturi pentru agenți

Le lipești într-o sesiune nouă, în rădăcina repo-ului. Înlocuiești ce e între `< >`.

**1. Începe o lucrare**

```
Lucrezi în repo-ul Multivers pentru <om>. Citește AGENTS.md, docs/echipa/README.md, docs/echipa/DIRECTIVE.md, docs/echipa/<om>.md și docs/echipa/stare/<om>.md. Rulează git fetch origin și git status. Lucrarea: <rezultatul urmărit>. Spune-mi ce zone atinge, cu cine se poate ciocni (uită-te în docs/echipa/stare/ și în branch-urile de pe origin) și care e cea mai mică schimbare sigură. Nu modifica nimic până nu confirm.
```

**2. Adu-mă la zi**

```
Lucrezi în repo-ul Multivers pentru <om>. Ultimul commit pe care l-am văzut din main e <hash>. Rulează git fetch origin, apoi git log --oneline <hash>..origin/main și citește docs/echipa/SCHIMBARI.md. Spune-mi, pe scurt: ce s-a schimbat în zonele de care depind, de ce, și ce am de făcut eu. Separă ce ai văzut în cod de ce doar scrie în documente.
```

**3. Cere ajutor sau o verificare**

```
Lucrezi în repo-ul Multivers pentru <om>. Am nevoie de <ajutor | verificare> la <fișier sau branch>. Scrie mesajul după formatul din docs/echipa/SABLOANE.md: o singură cerere precisă, dovezile (test, eroare, commit), zonele atinse și cine ar trebui să răspundă, după tabelul din AGENTS.md. Pune-l în docs/echipa/stare/<om>.md, la „Întrebări și blocaje deschise”, și arată-mi-l ca să-l trimit eu.
```

**4. Încheie sesiunea**

```
Încheiem sesiunea în repo-ul Multivers. Completează „Predare” în docs/echipa/stare/<om>.md, după șablonul din docs/echipa/SABLOANE.md: ce e gata, ce teste ai rulat cu adevărat și pe ce sistem, ce nu a fost verificat, ce a rămas și primul pas următor. Rulează git status și spune-mi separat ce e doar local, ce e urcat pe branch și ce e în main. Nu afirma un merge, o aprobare sau un test fără dovadă.
```
