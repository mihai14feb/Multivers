# packages/pqcrypto · securitate post-cuantică

**Responsabil:** Ana (Claude, contul 2). Mihai o verifică la final cu Mythos.

O bibliotecă Python mică, folosită de api și de worker-e.

```
packages/pqcrypto/
├── multivers_pqcrypto/
│   ├── envelope.py   criptare în plic: AES-256-GCM pentru fișier, cheia lui încapsulată cu ML-KEM-768 + X25519
│   ├── sign.py       semnături ML-DSA-65: aprobările artistului și manifestul de lansare
│   ├── keys.py       generarea și încărcarea cheilor
│   └── passport.py   pașaportul unei variante oficiale, semnat ML-DSA-65
└── tests/
```

Reguli: fără criptografie scrisă de mână, doar biblioteci verificate. Testele acoperă și cazurile care trebuie să eșueze (cheie greșită, semnătură modificată).

## Instalare și teste

```
uv pip install -e packages/pqcrypto[dev]
pytest packages/pqcrypto
```

## Bibliotecă

- `cryptography` (>= 47, PyCA): AES-256-GCM, X25519, HKDF-SHA256, ML-KEM-768 și ML-DSA-65 (FIPS 203 și 204, din OpenSSL). E biblioteca standard de criptografie din Python, are wheel-uri gata pentru Windows, macOS și Linux, deci nu trebuie compilat nimic (spre deosebire de liboqs-python).

## Cheia principală

- Calea vine din `MULTIVERS_MASTER_KEY_PATH` (implicit `data/keys/multivers_master_key`). O cale relativă pornește din rădăcina repo-ului (folderul cu `AGENTS.md`), nu din folderul curent, ca API-ul și worker-ele să găsească același fișier.
- Dacă lipsește, se generează la prima folosire, cu drepturi `600`. Un fișier existent nu e suprascris niciodată, nici când pornesc mai multe procese deodată.
- Fișierul ține cheia X25519, sămânța ML-KEM-768 și sămânța ML-DSA-65. Nu intră în git (`data/` e ignorat). Dacă îl pierzi, fișierele criptate cu el nu se mai pot deschide.

## Formatul unui fișier criptat (`envelope`)

```
MVPQ\x01 | id cheie (8) | ML-KEM-768 ct (1088) | X25519 efemer (32) | nonce (12) | cheia fișierului împachetată (48) | nonce (12) | date AES-GCM + tag (16)
```

1. Pentru fiecare fișier: o cheie AES-256 nouă (DEK) și nonce-uri noi.
2. ML-KEM-768 încapsulează un secret față de cheia publică; un X25519 efemer face al doilea secret.
3. Cheia de împachetare (KEK) = HKDF-SHA256(secret ML-KEM ‖ secret X25519), legată de ciphertext-ul ML-KEM, cheia efemeră și cheia publică X25519. Rămâne sigură cât timp măcar unul dintre cele două e sigur.
4. DEK e criptată cu KEK (AES-GCM), datele cu DEK (AES-GCM, tot antetul ca date asociate). Orice octet schimbat, inclusiv în antet, dă eroare.

```python
from multivers_pqcrypto import envelope
blob = envelope.encrypt_bytes(data)
data = envelope.decrypt_bytes(blob)          # DecryptionError la cheie greșită sau date modificate
envelope.encrypt_file("master.wav")          # scrie master.wav.enc
envelope.decrypt_file("master.wav.enc")      # scrie master.wav
```

## Semnăturile (`sign`)

ML-DSA-65 (FIPS 204), cu cheia din același fișier principal. API-ul construiește mesajul (aprobarea artistului: variantă, decizie, dată; manifestul pachetului de lansare) și îl dă aici.

```python
from multivers_pqcrypto import sign
signature, key_id = sign.sign(message)          # 3309 octeți, "mldsa65:<16 hex>"
sign.verify(message, signature, key_id)         # False la mesaj, semnătură sau cheie greșită
sign.public_key()                               # cheia publică, pentru verificare în afara aplicației
```

## Pașaportul unei variante (`passport`)

Un certificat JSON pentru fiecare variantă oficială: piesa, varianta, titlul, ISRC, lansarea, hash-ul SHA-256 al fișierului audio și al manifestului, plus aprobarea artistului (mesajul și semnătura ei ML-DSA-65). Totul e semnat ML-DSA-65 cu cheia label-ului.

```python
from multivers_pqcrypto import passport
p = passport.issue(info, audio, approval, manifest)   # info: track_id, track_title, variant_id, variant_type, title, isrc, release_id
v = passport.verify(p, audio)                          # v.ok, v.checks: (verificare, ok, detaliu)
```

`verify` pică dacă: s-a schimbat orice câmp, semnătura e modificată, cheia nu e a label-ului, aprobarea nu e semnată sau nu spune „approved” pentru varianta asta, ori fișierul audio diferă.
