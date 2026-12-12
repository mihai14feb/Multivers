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
- `windows/workere-reale.cmd`: după `porneste.cmd`, instalează și pornește worker-ele reale pe `video`, `radar`, `gpu` și `audio` (cere Node 22 și ffmpeg). Pentru audio alege singur PyTorch cu CUDA dacă găsește o placă NVIDIA (descărcare de vreo 2,5 GB), descarcă modelul de separare și arată pe ce treaptă va merge. Pentru video rulează `multivers_render.preflight --pregateste --randare` (browserul Remotion și un clip de probă). Dacă worker-ul audio nu se instalează, cozile lui rămân la cel simulat. Oprește worker-ele pornite mai devreme.
- `windows/verifica-reale.cmd`: testul mare, `verifica_complet.py --reale toate` (toate worker-ele reale instalate), pe o copie izolată.
- `windows/verifica-audio.cmd`: ce placă video vede worker-ul audio, ce treaptă de separare a ales și cât durează o piesă de 3 minute.
- `windows/actualizeaza.cmd`: doar `git pull`, fără să repornească nimic; API-ul se reîncarcă singur.
- `windows/porneste.cmd`: instalează Redis 8 și Python, completează `.env` și pornește API-ul.
