"""Criptează fișierele din stocare care au rămas în clar.

Când API-ul sau un worker pornește înainte să fie instalată criptarea (packages/pqcrypto), fișierele pe care le
scrie rămân în clar: se citesc în continuare, dar nu sunt protejate. Scriptul le rescrie criptat
(ML-KEM-768 + X25519), verifică fiecare fișier după scriere și îl pune la loc dacă verificarea pică.

    python scripts/cripteaza_stocarea.py            # criptează ce e în clar
    python scripts/cripteaza_stocarea.py --arata    # doar arată ce e în clar

Doar pentru stocarea pe disc (MULTIVERS_STORAGE=local, cea de la demo). Nu șterge și nu mută nimic.
"""

import argparse
import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "contracts"))

from multivers_contracts import storage  # noqa: E402

SKIP = (".meta.json", ".tmp")


def load_env() -> None:
    """Citește .env din rădăcina repo-ului, fără să suprascrie variabilele deja setate."""
    path = ROOT / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def is_encrypted(stat) -> bool:
    meta = {k.lower(): v for k, v in (stat.metadata or {}).items()}
    return meta.get(storage.ENC_META) == storage.ENC_VALUE or meta.get(f"x-amz-meta-{storage.ENC_META}") == storage.ENC_VALUE


def plain_keys(client: storage.LocalClient, bucket: str) -> list[str]:
    base = client.root / bucket
    if not base.is_dir():
        return []
    keys = [p.relative_to(base).as_posix() for p in sorted(base.rglob("*")) if p.is_file() and not p.name.endswith(SKIP)]
    return [k for k in keys if not is_encrypted(client.stat_object(bucket, k))]


def encrypt_key(client: storage.LocalClient, bucket: str, key: str) -> None:
    stat = client.stat_object(bucket, key)
    data = storage.get_bytes(client, bucket, key)
    try:
        storage.put_bytes(client, bucket, key, data, stat.content_type)
        if not is_encrypted(client.stat_object(bucket, key)) or storage.get_bytes(client, bucket, key) != data:
            raise RuntimeError("fișierul recitit nu e cel scris")
    except Exception:
        # la loc, în clar, exact cum era
        client.put_object(bucket, key, io.BytesIO(data), len(data), content_type=stat.content_type, metadata=stat.metadata)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Criptează fișierele din stocare rămase în clar.")
    parser.add_argument("--arata", action="store_true", help="doar arată ce e în clar, fără să schimbe nimic")
    args = parser.parse_args(argv)
    load_env()
    client, bucket = storage.make_client(), storage.bucket_name()
    if not isinstance(client, storage.LocalClient):
        print("Scriptul merge doar cu stocarea pe disc (MULTIVERS_STORAGE=local).")
        return 2
    keys = plain_keys(client, bucket)
    if not keys:
        print("Toate fișierele din stocare sunt criptate.")
        return 0
    print(f"{len(keys)} fișiere în clar, în {client.root / bucket}:")
    if args.arata:
        for key in keys:
            print(f"  {key}")
        return 0
    if not storage.encryption_enabled():
        print("Criptarea nu e disponibilă aici: instalează packages/pqcrypto (și nu pune MULTIVERS_ENCRYPT=0).")
        return 2
    failed = 0
    for key in keys:
        try:
            encrypt_key(client, bucket, key)
            print(f"  criptat   {key}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  NU a mers {key}: {exc}")
    print(f"Gata: {len(keys) - failed} criptate" + (f", {failed} rămase în clar." if failed else "."))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
