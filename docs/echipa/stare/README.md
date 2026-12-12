# Stare: cine ce face

Câte un fișier pe om. **Fiecare își modifică doar fișierul lui**, pe branch-ul lui, deci nu apar conflicte la merge. Șablonul e în [SABLOANE.md](../SABLOANE.md).

| Om | Fișier |
| --- | --- |
| Mihai | [mihai.md](mihai.md) |
| Andrei | [andrei.md](andrei.md) |
| Iustin | [iustin.md](iustin.md) |
| Ana | [ana.md](ana.md) |

## Când îl actualizezi

La fiecare push în care s-a schimbat ceva ce îi interesează pe alții: ai început sau ai terminat o lucrare, atingi zona altcuiva, ești blocat, predai lucrul. Nu scrii „am mai lucrat puțin”.

## Cum citești starea proaspătă

Starea din `main` e veche cât ultimul merge. Cea proaspătă e pe branch-ul omului:

```
git fetch origin
git log --remotes -1 --format="%h %cr %an" -- docs/echipa/stare/andrei.md    # ultimul commit care a atins fișierul, pe orice branch
git show <hash-ul de mai sus>:docs/echipa/stare/andrei.md
```

Dacă prima comandă nu afișează nimic, clona ta urmărește doar `main` (se întâmplă în sesiunile din cloud ale agenților). Adu toate branch-urile cu `git fetch origin "+refs/heads/*:refs/remotes/origin/*"` și încearcă din nou.

**Mesajele pentru tine** sunt în fișierul celui care întreabă. Le găsești pe toate branch-urile:

```
git grep -n "→ Ana" $(git for-each-ref --format="%(refname:short)" refs/remotes/origin) -- docs/echipa/stare
```

Alte căutări utile:

```
git branch -r --sort=-committerdate --format="%(committerdate:relative) %(refname:short)"   # ce branch-uri s-au mișcat
git grep -n -e "BLOCAT" -e "ÎNTREBARE" origin/main -- docs/echipa/stare                      # ce e deschis în main
git log --oneline origin/main..origin/andrei/render                                         # ce are un branch și main nu
```

Pe site-ul GitHub: alegi branch-ul omului din stânga sus, apoi `docs/echipa/stare/`. Lista de pull requesturi arată ce așteaptă să intre în `main`.

## Cum știi că o stare e veche

Compari rândul „Actualizat” cu ultimul commit de pe branch-ul omului. Dacă branch-ul s-a mișcat după, starea e în urmă: întrebi omul, nu presupui.

## Ce nu face

Un fișier de stare nu rezervă nimic și nu anunță pe nimeni. Dacă vrei să atingi un fișier comun, o scrii aici **și** îi spui responsabilului. O notă care nu a fost urcată cu `git push` nu există pentru ceilalți.
