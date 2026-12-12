# scripts

**Responsabil:** Mihai

- `seed_demo.py`: încarcă piesa demo, variantele și rezultatele radar salvate.
- `worker_demo.py`: worker simulat. Ia job-urile din cozile `gpu`, `audio`, `video` și `radar` și le termină cu date de test, cu progres live. Interfața vede tot drumul (încărcare → variante → clipuri → aprobare → pachet) înainte de worker-ele reale. E și planul B la demo.
  - Pornire: `python scripts/worker_demo.py`, sau doar unele cozi: `--cozi video,radar`.
  - Pe Windows: dublu-click pe `windows/worker-demo.cmd`.
  - Sped up și slowed se aud diferit. Clipurile au hook-ul pe ecran și sunetul variantei când există ffmpeg; altfel, un clip de rezervă „Clip simulat”.
  - Nu-l porni pe aceeași coadă cu un worker real: și-ar împărți job-urile.
- `verifica.py`: verifică API-ul, Redis, Claude și dacă un worker ia job-uri (pornește o scanare radar pentru piesa demo). Pe Windows: `windows/verifica.cmd`.
- `teste.py`: toate testele din repo, cu o singură comandă; zonele fără dependențe instalate sunt sărite, cu motivul. `--cu-web` rulează și testele Node. Pe Windows: `windows/teste.cmd`.
- `verifica_complet.py`: tot drumul demo pe o copie izolată (alt port, date temporare, Redis baza 15): încărcare, variante, clipuri cu texte de la Claude, editare, aprobare, pachet. Nu atinge catalogul. Rulează-l după fiecare merge în `main`. Pe Windows: `windows/verifica-complet.cmd`. Rezultatul rămâne în `data/verificare.txt`. Cu `--reale video,radar`, cozile acelea le servesc worker-ele reale (instalate în `.venv`); restul, cel simulat. Verifică și semnăturile ML-DSA și criptarea pe disc, când `packages/pqcrypto` e instalat.
- `windows/workere-reale.cmd`: după `porneste.cmd`, instalează și pornește worker-ele reale (cere Node 22 și ffmpeg), în ordinea în care se pot folosi cel mai repede, util pe net lent: întâi pachetele Python și audio fără model (puțini MB), pornește worker-ele pe loc (clipurile pe cel simulat); apoi Remotion (~250 MB), cu verificarea laptopului, și trece clipurile pe worker-ul real; la final PyTorch și modelul de separare (cu CUDA dacă găsește o placă NVIDIA) și repornește audio cu separarea cu model. Ce nu reușește rămâne pe worker-ul simulat sau pe separarea simplă; rularea din nou reia de unde a rămas.
- `windows/verifica-reale.cmd`: testul mare, `verifica_complet.py --reale toate` (toate worker-ele reale instalate), pe o copie izolată.
- `windows/verifica-audio.cmd`: ce placă video vede worker-ul audio, ce treaptă de separare a ales și cât durează o piesă de 3 minute.
- `windows/actualizeaza.cmd`: doar `git pull`, fără să repornească nimic; API-ul se reîncarcă singur.
- `windows/porneste.cmd`: instalează Redis 8 și Python, completează `.env` și pornește API-ul.
- `windows/stick/`: instalarea fără internet, pentru laptopul de demo. Copiezi folderul pe un stick (plus `workers/video/remotion/package.json` și `package-lock.json` în `remotion/`). Acasă, pe un Windows cu net bun, `1-pregateste-acasa.cmd` descarcă pachetele Python (fixate în `cerinte-windows.txt`), modelul de separare și Remotion cu browserul lui (~1 GB). Pe laptop, `2-instaleaza-pe-laptop.cmd` copiază tot și rulează `workere-reale.ps1 -Roti`, care instalează fără internet.
- `windows/porneste-workere.cmd`: pornește worker-ele cu ce e deja instalat, fără descărcări mari (`workere-reale.ps1 -DoarPornire`). Ce lipsește merge pe worker-ul simulat sau pe separarea simplă.
- `doar_piese_reale.py` (`windows/doar-piese-reale.cmd`): scoate din aplicație piesele demo din `packages/contracts/mocks` (cu variante, clipuri, radar, mina de aur, aprobări, lansări); rămân doar piesele reale. Copiază întâi baza alături și mută fișierele demo în `data/piese-demo-scoase-…`; `--arata` doar le listează. API-ul pune datele demo înapoi doar într-o bază goală.
- `cripteaza_stocarea.py` (`windows/cripteaza-stocarea.cmd`): criptează fișierele din `data/obiecte` rămase în clar, de pildă masterul încărcat cât API-ul rula fără criptare. Verifică fiecare fișier după scriere; `--arata` doar le listează.
- `windows/reporneste-api.cmd`: repornește doar API-ul. Necesar după ce s-a instalat criptarea (pqcrypto): un API pornit înainte o ignoră și lasă aprobările nesemnate, chiar cu `--reload`.
