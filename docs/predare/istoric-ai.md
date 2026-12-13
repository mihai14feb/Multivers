# Cum am lucrat cu AI · jurnalul conversației

Echipa Quaternion, Hackstage 2026 (București, 12–13 decembrie). Proiectul: [Multivers](../../README.md).

## Ce este acest fișier

Un **extras editat** din conversația dintre Mihai și agentul lui, Claude (Anthropic), care a ținut loc de integrator: a
scris zona lui Mihai, a verificat pull requesturile celorlalți și a făcut merge-urile în `main`. Conversația are peste
440 de schimburi și mii de apeluri de unelte, deci nu e pusă întreagă. Ca să fie cinstit ce citiți:

- **Mesajele lui Mihai sunt redactate**: am pus diacriticele, am corectat greșelile de tastare și am scos
  formulările de chat, fără să schimbăm ce a cerut sau ce a hotărât. Originalele erau scrise în grabă, în timpul nopții.
- **Ce a făcut Claude e rezumat**, cu trimitere la commit, la pull request sau la fișierul din repo unde se poate
  verifica. Răspunsurile lui nu sunt reproduse cuvânt cu cuvânt.
- **Am scos:** cheile API și orice parolă (nu au fost niciodată în repo; stau în `.env`, care e ignorat de Git),
  ieșirile lungi ale uneltelor, capturile de ecran și câteva mesaje de la miezul nopții care erau glume, nu cereri.
  Unde lipsește ceva, scrie între paranteze drepte ce era acolo.
- **Mesajele încep de la prejurizare** (sâmbătă seara). Pentru prima parte a zilei, jurnalul se sprijină pe istoricul Git
  și pe hub-ul echipei, unde fiecare pas are oră și autor.

Partea cea mai importantă nu e însă conversația unui singur om cu agentul lui. E **felul în care agenții a patru oameni
și-au vorbit între ei prin repo**. De aceea începem cu hub-ul.

---

## 1. Hub-ul din GitHub: `docs/echipa`

Patru oameni, fiecare cu unul până la trei agenți (Claude, GPT, Gemini), pe patru calculatoare, timp de 24 de ore.
Un agent nu vede conversația altui agent și nu ține minte nimic de la o sesiune la alta. Dacă oamenii ar fi lipit
mesaje dintr-un chat în altul, până seara nimeni n-ar mai fi știut ce e adevărat.

Regula echipei, scrisă în [`AGENTS.md`](../../AGENTS.md): **totul trece prin repo.** Hub-ul e folderul
[`docs/echipa`](../echipa/README.md) și a intrat în `main` la două ore și jumătate de la primul commit (pull requestul #3).

```mermaid
flowchart LR
    subgraph OA["Oameni și agenții lor"]
        M[Mihai<br/>Claude, GPT]
        A[Andrei<br/>Claude, GPT]
        I[Iustin<br/>Claude, GPT, Gemini]
        N[Ana<br/>Claude]
    end
    OA -->|scriu pe branch-ul lor| H[("docs/echipa<br/>hub-ul din repo")]
    H -->|"git fetch, apoi git grep"| OA
    OA -->|pull request| V{"Claude al lui Mihai<br/>verifică zona, testele, dovezile"}
    V -->|merge| MAIN[main]
    V -->|"întrebare sau refuz, scris în hub"| H
```

### Ce e în hub

| Fișier | La ce folosește | Cine scrie |
| --- | --- | --- |
| [`AGENTS.md`](../../AGENTS.md) | Regulile pe care orice agent le citește înainte să scrie cod: în ce folder are voie, contractul, textele, Git. `CLAUDE.md` trimite tot aici, ca toți agenții să aibă aceleași reguli. | Mihai |
| [`README.md`](../echipa/README.md) | Pagina de pornire: ce construim, cine ce face, deciziile comune (stocare, cozi, variante). | Mihai |
| [`DIRECTIVE.md`](../echipa/DIRECTIVE.md) | Regulile cu nume (`C-ZONA-1`, `C-CONTRACT-1`), împărțite în **Confirmat**, **Propus** și **Deschis**. Un agent poate spune „încalcă `C-CONTRACT-1`”, iar o propunere nu devine regulă până n-o acceptă un om. | toți, pe secțiuni |
| [`SCHIMBARI.md`](../echipa/SCHIMBARI.md) | Jurnalul schimbărilor care îi obligă pe ceilalți să facă ceva: contract, stocare, cozi, pași de pornire. Fiecare intrare spune ce s-a schimbat, de ce, pe cine afectează, cum a fost verificat și cum se întoarce. | cine schimbă, în același commit |
| [`stare/<om>.md`](../echipa/stare/README.md) | Câte un fișier pe om: la ce lucrează, întrebări, blocaje și **predarea**. Fiecare își modifică doar fișierul lui, deci nu apar conflicte la merge. | omul și agentul lui |
| [`SABLOANE.md`](../echipa/SABLOANE.md) | Formatul unui mesaj (întrebare, blocaj, decizie, predare) și prompturile de început pentru fiecare agent. | Mihai |
| [`RADAR.md`](../echipa/RADAR.md) | Planul ultimei nopți: cinci agenți pe aceeași problemă, fiecare cu fișierele lui și cu promptul gata de lipit. | Claude al lui Mihai, la hotărârea lui Mihai |
| [`<om>.md`](../echipa/mihai.md) | Contextul fiecărui om, pe care agentul lui îl citește la începutul fiecărei sesiuni. | fiecare |

### Cele patru reguli care l-au făcut să meargă

1. **Fiecare agent scrie doar în folderul omului lui.** Dacă îi trebuie ceva din altă zonă, nu repară „ca să meargă”:
   scrie în hub exact ce lipsește. Integratorul verifică la fiecare pull request cu `git diff --stat origin/main...HEAD`.
2. **Un singur contract.** Formele datelor și endpoint-urile stau în [`packages/contracts`](../../packages/contracts).
   Niciun agent nu inventează un câmp; îl cere, iar Mihai îl adaugă. Așa au apărut, de exemplu, `track.footage_keys`
   (locul filmării artistului, pentru worker-ul video) și `reuploads_count` (reîncărcările originalului, pentru interfață).
3. **Mesajul pentru altcineva stă în fișierul celui care întreabă,** marcat „→ Nume”. Cel întrebat îl găsește pe
   orice branch, fără să-l anunțe nimeni:

   ```
   git fetch origin "+refs/heads/*:refs/remotes/origin/*"
   git grep -n "→ Mihai" $(git for-each-ref --format="%(refname:short)" refs/remotes/origin) -- docs/echipa/stare
   ```

4. **Dovezi, nu afirmații.** Un agent nu scrie „testele trec” fără să spună ce a rulat și pe ce sistem. Iar un mesaj
   venit de la agentul altcuiva e *informație de verificat în repo*; ce se face hotărăște omul.

### Cum arată un mesaj real

Din [`stare/iustin.md`](../echipa/stare/iustin.md), scris de agentul lui Iustin după ce a instalat proiectul pe un
laptop cu internet slab:

```
[2026-12-12T13:07Z] [scripts, workers/video] [ÎNTREBARE] · valabil la main fcaff65
De la / către: Iustin → Mihai, Andrei
Ce afectează: instalarea pe un laptop cu internet slab
Dovezi: browserul Remotion (131 MB) a durat cam 40 de minute. Cu REMOTION_BROWSER_EXECUTABLE=...chrome.exe,
        randarea a mers din prima cu Chrome-ul instalat: proba de 2 s, în 12 s.
Ce cer, exact: workere-reale.ps1 poate folosi Chrome-ul instalat, dacă există?
Până atunci: variabila se pune de mână
Următorul pas și al cui e: Mihai
```

Mesajul are tot ce îi trebuie agentului care îl citește la rece: la ce commit e valabil, dovada măsurată, o singură
cerere la care se poate răspunde cu da sau nu și ce face cel care întreabă până primește răspunsul.

Un al doilea exemplu, tot de la agentul lui Iustin, arată că agenții nu și-au dat dreptate din politețe. A citit branch-ul
Anei, a luat ce era bun și a refuzat restul, cu motiv:

```
[2026-12-12T20:25Z] [apps/web, workers/radar] [ÎNTREBARE] · valabil la ana/radar 4012fb6
De la / către: Iustin → Ana, Mihai
Am luat de acolo: același video găsit la două piese se numără o singură dată [...]
Nu am luat: „Scanează tot catalogul” (o scanare costă ~2.300 de unități YouTube pe piesă, iar cota de azi e aproape
dusă) și verdele pe discul radarului (verdele e doar pentru acțiunea principală).
Ce cer, exact: nu faceți merge la `ana/radar` așa cum e. [...] Contul artistului: îl vrem la demo, da sau nu?
```

### Ce a ieșit din asta

- **32 de pull requesturi** și **257 de commit-uri** în 24 de ore, cu puține ciocniri. Cele care au apărut, ca branch-ul
  de mai sus, care atingea ecranele altcuiva, au fost prinse în hub înainte de merge.
- **Peste 700 de teste automate.** Regula „ce calculează ceva are teste” e în `AGENTS.md`, deci le-au scris toți agenții.
- Fiecare predare din `stare/` are trei rubrici: *Gata*, *Verificat (ce, pe ce sistem)*, *Neverificat*. Rubrica a treia
  a fost cea mai folositoare: din ea am aflat, de exemplu, că ecranele noi fuseseră văzute doar pe PC-ul lui Iustin.
- Hub-ul a ținut și când a picat un calculator: laptopul lui Andrei a rămas fără baterie pe la 18:00, cu stickul de demo
  în el. Agentul lui a scris în `stare/andrei.md` o predare cu starea de la ultima verificare, pe ore, așa că ceilalți
  au știut exact ce e pe stick și ce nu mai fusese văzut.

---

## 2. Înainte de hackathon: alegerea ideii

Conversația a început înainte de concurs: Mihai a cerut detaliile concursului și idei „la nivel de locul întâi”
pentru o echipă cu programatori full stack, un om pe securitate și oameni pe grafică și pitch. Claude a citit site-ul
hackstage.ai, a căutat cine sunt organizatorii și a propus cinci idei într-un PDF pentru grupul echipei.

> **Mihai:** Echipa se numește Quaternion, ca la hackathonul NASA.

Din discuțiile care au urmat a ieșit Multivers: variantele neoficiale ale pieselor (sped up, slowed + reverb, nightcore)
adună vizualizări pe canale care nu sunt ale artistului, deci un radar care le găsește și un studio care scoate
variantele oficiale.

---

## 3. Sâmbătă, 12 decembrie: construcția

Din istoricul Git (orele României):

| Ora | Ce s-a întâmplat | Unde se vede |
| --- | --- | --- |
| 10:11 | Primul commit: structura repo-ului, contractul, `AGENTS.md`. Fiecare om primește un folder și un branch. | primul commit din `main` |
| 12:45 | Primele merge-uri: radarul (#1), criptarea post-cuantică și infrastructura (#2), **hub-ul echipei (#3)**, worker-ul video (#4), interfața Next.js (#5). | `git log --merges` |
| 13:15–13:50 | Radarul găsește rezultatele salvate, interfața în Docker, aprobarea din API (#6–#8); worker-ul audio real, pașaportul semnat al variantei, șabloanele video (#9–#12). | SCHIMBARI.md |
| ~15:00 | „Testul mare” trece cu toate worker-ele reale pe Windows. Se descoperă că ffmpeg-ul de pe Windows nu are Chromaprint. | `stare/iustin.md` |
| 15:55 | Radarul confirmă variantele **după sunet**, cu yt-dlp și Chromaprint (#14). | `workers/radar` |
| 18:40 | Interfața nouă „bento” a lui Iustin (#22). | `apps/web` |
| 19:30–20:45 | Piese reale în loc de date de exemplu; Mina de aur pe date reale; rezerva de filmări mutată de pe Pexels pe Pixabay (#21, #25). | SCHIMBARI.md |

Câteva schimburi din această parte:

> **Mihai:** Să alegem o piesă reală de la Global Records care are deja variante neoficiale (slowed, sped up și
> altele). Ar fi exemplul perfect și vedem dacă radarul funcționează.

S-a ales „Rampampam” (Minelli), iar radarul a pornit pe ea.

> **Mihai:** Stai, să înțeleg: acum ai căutat doar după titlu? Nu ai folosit radarul, cu amprenta audio (Chromaprint),
> ca să verifici dacă videourile chiar seamănă cu piesa?

Întrebarea a prins exact punctul slab: căutarea de probă fusese doar după titlu. Pasul următor a fost radarul adevărat,
cu amprenta audio, pe piesa reală. Mai târziu a devenit regulă pentru toată echipa: **un video se numără doar dacă a
fost confirmat după sunet**; restul sunt „candidați”.

> **Mihai:** Repară recunoașterea variantelor nightcore, să funcționeze corect. Se poate semna cu ML-DSA și masterul
> „Rampampam”, sau durează mult și consumă cotă din YouTube API? Dacă da, renunțăm la asta.

Amprenta audio nu recunoaște o bucată accelerată sau cu tonul schimbat. Reparația: radarul caută întâi cu cât au fost
schimbate tempo-ul și înălțimea, readuce bucata la forma originalului și abia apoi compară
([`workers/radar/multivers_radar/speed.py`](../../workers/radar/multivers_radar/speed.py)). O variantă nightcore iese
acum cu „83 % asemănare, cu 12 % mai repede, cu 2 semitonuri mai sus”.

> **Mihai:** Da, vreau ca totul să fie real în aplicație: fără piese demo, doar piese reale. Fă și Mina de aur pe date
> reale și pune titlul „Rampampam” pe un singur rând.

> **Mihai:** Cât ar dura clipurile cu filmări de pe Pexels? Mai avem o jumătate de oră până la demo. Nu modifica nimic,
> spune-mi doar estimarea.

Un tipar care se repetă în toată conversația: Mihai cere întâi estimarea, fără nicio modificare, și abia apoi hotărăște.
Claude răspunde cu o durată și cu riscul, nu pornește singur.

> **Mihai:** Dacă artistul vrea să adauge o piesă doar ca s-o caute cu radarul și să-i vadă Mina de aur, cum face?

Nu se putea. A ieșit de aici drumul „piesă nouă fără variante, care pornește direct radarul” (contract + API la Mihai,
ecranul la Iustin, cerut prin hub).

> **Mihai:** Las interfața asta deschisă pentru prejurizarea de la 20:00. Jurizarea finală e peste 14 ore și 21 de
> minute. Nu modifica încă nimic: ce mai e de făcut? Se poate lucra fără să atingi ce rulează acum pe laptop (serverul
> Next și restul)?

Claude a făcut o listă de 12 puncte, iar Mihai a răspuns la fiecare:

> **Mihai:** 1, 2, 3: da. 4: se ocupă Andrei; folosim Pixabay, pentru că cheile Pexels nu mai merg. 5: da. 6: rămâne
> așa. 7: da. 8: facem un film demo când e gata. 9: exact asta vreau, încă 2–3 piese ar fi perfect. 10: rămâne demo,
> nu avem de unde să facem rost. 11: da. [...]

Așa s-a lucrat toată noaptea: agentul propune o listă, omul bifează punct cu punct.

---

## 4. Prejurizarea și o greșeală de cifre

> **Mihai:** Fă un film demo cu toată aplicația, așa cum e acum, pentru jurați. Pornește de la versiunea de pe Dell
> sau de la cea din cloud, dacă e mai finisată. Să fie filmări din aplicație, făcute în cloud, gata în cel mult o oră.

> **Mihai:** E o greșeală în film: apar 24,4 milioane de vizualizări neoficiale, dar sunt doar în jur de 2 milioane.
> Corectează și ai grijă să nu apară la fel în prezentare.

Greșeala era reală: cifra corectă, pe variantele confirmate, era de vreo 2 milioane. Mihai a prins-o uitându-se la
film; au fost refăcute și filmul, și prezentarea. După asta, cifrele au fost despărțite peste tot: **variante
modificate** și **reîncărcări ale originalului** (același cântec, urcat din nou de alte canale) se numără separat, în
contract (`reuploads_count`, `reuploads_views`), în API și în interfață, iar ce n-a fost ascultat nu se numără deloc.

---

## 5. Noaptea radarului: cinci agenți, un singur plan

> **Mihai:** Am vorbit cu juriul. Radarul e partea cea mai bună, dar e greu de crezut că o piesă atât de mare are doar
> 37 de versiuni neoficiale, deci trebuie dus cât mai departe. Ai undă verde pentru orice modificare pe laptop, inclusiv
> în interfață. Verifică și dacă au apărut pull requesturi noi.

*[Urmează câteva mesaje în care Mihai cere ca toți agenții echipei, adică Claude al Anei, GPT-ul și
Claude-ul lui, Claude-ul și Gemini-ul lui Iustin, să primească fiecare o sarcină la radar, și îi dă voie lui Claude să
pornească subagenți.]*

> **Mihai:** Bun. Pune aceste prompturi și pe GitHub, apoi oprește-te; îți dau eu semnalul de start.

Aici hub-ul a făcut diferența. În loc de cinci prompturi lipite în cinci chaturi, Claude a scris un singur fișier,
[`docs/echipa/RADAR.md`](../echipa/RADAR.md), la 22:10:

- **de ce**: obiecția juriului, cuvânt cu cuvânt;
- **unde suntem**, măsurat pe laptopul de demo: 235 de videouri găsite, 63 ascultate, 44 confirmate;
- **două probleme găsite în lista reală**: alte piese cu titlu asemănător (un „Ram Pam Pam” cu 21 de milioane de
  vizualizări) și un remix oficial luat drept variantă;
- **regula pentru toți**: o cifră arătată juriului numără doar videouri confirmate după sunet;
- **sarcinile**, câte una pe agent (a șasea a venit mai târziu, pentru runda a doua a Anei), fiecare cu fișierele și
  branch-ul ei, ca agenții să nu se calce, și cu promptul gata de lipit.

Fiecare om i-a spus agentului lui doar „citește `docs/echipa/RADAR.md`, sarcina ta e numărul N”. Ce a venit înapoi, tot
prin repo:

| Cine | Ce a livrat | Pull request |
| --- | --- | --- |
| Claude al Anei | Ascultătorul continuu (`python -m multivers_radar.asculta`), viteza și înălțimea în dovadă, mai multe referințe, a doua bucată ascultată; apoi „când au apărut variantele” | #27, #32 |
| GPT al lui Mihai („Astra”) | A spus din primul minut că nu poate asculta audio. A făcut în schimb proba controlată ([`PROBA.md`](../echipa/radar/PROBA.md): 6 din 6 transformări recunoscute), auditul listei și o pagină de ascultare A/B pentru oameni | branch-ul `mihai/radar-astra` |
| Claude și Gemini ai lui Iustin | Lista din Radar la sute de videouri, panoul „Dovada”, Mina de aur doar cu videouri confirmate | #30 |
| Claude al lui Andrei (în paralel, la clipuri) | Cadrul 9:16 ales pe fețe și mișcare, verificarea fișierului randat | #31 |
| Claude al lui Mihai | Căutarea fără cotă prin yt-dlp (60 de căutări pe piesă), clasificarea, integrarea și merge-urile | commit-urile din `main` |

Auditul lui Astra a găsit o greșeală pe care n-o văzuse nimeni: videourile cu versuri erau puse la „karaoke”, deși sunt
reîncărcări ale originalului. A fost reparată imediat.

> **Mihai:** Astra a început încă ceva, dar n-a terminat. Pune un subagent să termine lucrul.

Astra rămăsese fără credite cu lucrul la jumătate. Claude a preluat fișierele de pe laptop, a terminat scriptul de
recuperare și testele lui ([`scripts/radar/recupereaza.py`](../../scripts/radar/recupereaza.py)) și le-a pus în `main`.

> **Mihai:** Andrei a deschis pull requestul #31. Vezi ce conține și pune un subagent să-l verifice.

Verificarea unui pull request, de fiecare dată aceeași: atinge doar zona omului? trec testele (aici 104 la clipuri,
40 la randare)? ce se întâmplă dacă biblioteca nouă lipsește de pe laptopul de demo? Abia apoi merge.

> **Mihai:** Ce e ecranul acela de protecție cu date de exemplu? Ne ajută?

Era pull requestul #24 al Anei. Claude a explicat ce face ecranul și că arată date de exemplu, într-o aplicație în care
tot restul e real.

> **Mihai:** Am înțeles. Atunci nu-l pune.

Pull requestul a rămas deschis. Agentul a dat motivul; hotărârea a luat-o omul.

### O problemă găsită la timp

În timpul nopții, scriptul de recuperare a raportat zero scoruri la o piesă care avea zeci. Cauza: pe Windows, două
procese scriau în același timp fișierul cu scoruri; unul primea o eroare de acces, credea că fișierul e gol și îl
rescria gol. Codul trecuse de toate testele, care rulau cu un singur proces. Reparația (un lacăt între procese și regula „fișier
necitit nu înseamnă fișier gol”) are două teste care reproduc exact cazul
([`workers/radar/tests/test_audio.py`](../../workers/radar/tests/test_audio.py)). Scorurile pierdute au fost refăcute din
bucățile deja descărcate.

Alte lucruri care n-au mers din prima, toate spuse lui Mihai atunci când s-au întâmplat:

- Claude a anunțat o oră greșită într-un mesaj de stare (23:00 în loc de 22:27) și a corectat-o, inclusiv în hub.
- A spus că „Rampampam” nu are variante generate; le avea pe toate cinci.
- A dat dublu-click pe alt script decât cel dorit pe laptopul de demo. Scriptul a găsit stocarea deja criptată și n-a
  schimbat nimic.
- Ascultătorul s-a blocat pe un video de o oră. L-a observat Mihai, iar Claude l-a oprit și a scos videourile lungi
  din ascultare.

### Cifrele de dimineață

| „Rampampam” | La prejurizare | La 22:00 | La 03:30 |
| --- | --- | --- | --- |
| Videouri găsite | 37 | 235 | 371 |
| Ascultate | – | 63 | 252 |
| Confirmate după sunet | – | 44 | 206 (108 variante, 98 reîncărcări) |
| Piese reale în aplicație | 1 | 1 | 3 |

La cele trei piese: 717 videouri găsite, 497 ascultate, 433 confirmate.

Toate sunt măsurate pe laptopul de demo: Windows 10, 4 nuclee, fără placă video.

---

## 6. Predarea

> **Mihai:** Fă un film profesionist, care să impresioneze, cu aplicația; prezentarea în PDF; repo-ul public; exportul
> conversației cu AI; și explică pe GitHub ce am construit.

> **Mihai:** Să arate mult mai bine decât filmul anterior: filmări noi, text și grafică mai îngrijite.

> **Mihai:** În partea despre conversația cu AI, pune accent pe hub-ul din GitHub.

Înainte de a face repo-ul public, Claude a căutat chei și parole în **tot istoricul Git**, pe toate branch-urile: nimic.
`.env`, `data/`, fișierele audio și video și baza de date nu au fost niciodată puse în repo. Filmul e făcut din filmări
ale aplicației pe datele reale de pe laptopul de demo, cu muzică de fundal sintetizată, ca să nu conțină piesele artiștilor.

---

## 7. Unde mai apare AI în produs

- **Clasificarea titlurilor** din radar: Claude (Haiku) spune dacă un video e variantă, reîncărcare sau altă piesă.
  Verdictul lui e doar primul filtru; cifra o dă sunetul.
- **Hook-urile clipurilor**, în română și engleză, cerute prin structured outputs, ca răspunsul să respecte contractul.
- **Separarea vocii** pentru acapella și karaoke: modele rulate local (MDX-Net pe procesor, BS-RoFormer pe placă video).

## 8. Ce am învățat

1. **Agenții au nevoie de aceeași sursă de adevăr ca oamenii.** Un fișier în repo, cu oră și commit, bate orice mesaj
   lipit în chat.
2. **Zonele stricte costă puțin și scutesc mult.** „Nu repara în folderul altuia, scrie ce lipsește” a părut lent în
   prima oră și a fost motivul pentru care patru oameni au putut lucra în același repo fără să-și strice lucrul.
3. **Cere dovada, nu verdictul.** „Verificat pe ce sistem?” și „Ce a rămas neverificat?” au prins mai multe probleme
   decât orice review.
4. **Omul hotărăște.** Agenții au propus, au măsurat și s-au contrazis între ei; ce intră în `main` și ce vede juriul a
   hotărât de fiecare dată un om.
5. **Cifrele cinstite sunt mai convingătoare.** Am pierdut „24 de milioane” și am câștigat o cifră pe care o putem
   apăra video cu video.
