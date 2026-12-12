# packages/pqcrypto · securitate post-cuantică

**Responsabil:** Ana (Claude, contul 2). Mihai o verifică la final cu Mythos.

O bibliotecă Python mică, folosită de api și de worker-e.

```
packages/pqcrypto/
├── multivers_pqcrypto/
│   ├── envelope.py   criptare în plic: AES-256-GCM pentru fișier, cheia lui încapsulată cu ML-KEM-768 + X25519
│   ├── sign.py       semnături ML-DSA-65: aprobările artistului și manifestul de lansare
│   └── keys.py       generarea și încărcarea cheilor
└── tests/
```

Reguli: fără criptografie scrisă de mână, doar biblioteci verificate. Testele acoperă și cazurile care trebuie să eșueze (cheie greșită, semnătură modificată).
