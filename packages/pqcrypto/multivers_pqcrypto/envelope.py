import os
import secrets
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import keys

MAGIC = b"MVPQ\x01"
KEY_ID, MLKEM_CT, X25519_PK, NONCE, WRAPPED = 8, 1088, 32, 12, 48
HEADER = len(MAGIC) + KEY_ID + MLKEM_CT + X25519_PK + NONCE + WRAPPED + NONCE
SUFFIX = ".enc"


class DecryptionError(ValueError):
    pass


def _kek(ss_mlkem: bytes, ss_x25519: bytes, ct: bytes, eph: bytes, recipient: bytes) -> bytes:
    return HKDF(hashes.SHA256(), 32, None, b"multivers/pq1/kek" + ct + eph + recipient).derive(ss_mlkem + ss_x25519)


def encrypt_bytes(data: bytes, public: keys.PublicKey | None = None) -> bytes:
    public = public or keys.master_key().public
    ss_mlkem, ct = public.mlkem.encapsulate()
    eph = X25519PrivateKey.generate()
    eph_pk, recipient = eph.public_key().public_bytes_raw(), public.x25519.public_bytes_raw()
    kek = _kek(ss_mlkem, eph.exchange(public.x25519), ct, eph_pk, recipient)
    dek, wrap_nonce, nonce = AESGCM.generate_key(256), secrets.token_bytes(NONCE), secrets.token_bytes(NONCE)
    prefix = MAGIC + bytes.fromhex(public.key_id)
    header = prefix + ct + eph_pk + wrap_nonce + AESGCM(kek).encrypt(wrap_nonce, dek, prefix) + nonce
    return header + AESGCM(dek).encrypt(nonce, bytes(data), header)


def decrypt_bytes(blob: bytes, key: keys.MasterKey | None = None) -> bytes:
    blob = bytes(blob)
    if len(blob) < HEADER + 16 or not blob.startswith(MAGIC):
        raise DecryptionError("Nu e un fișier criptat de Multivers sau e trunchiat.")
    key = key or keys.master_key()
    i = len(MAGIC)
    key_id, i = blob[i:i + KEY_ID], i + KEY_ID
    ct, i = blob[i:i + MLKEM_CT], i + MLKEM_CT
    eph_pk, i = blob[i:i + X25519_PK], i + X25519_PK
    wrap_nonce, i = blob[i:i + NONCE], i + NONCE
    wrapped, i = blob[i:i + WRAPPED], i + WRAPPED
    nonce, header = blob[i:i + NONCE], blob[:HEADER]
    if key_id != bytes.fromhex(key.key_id):
        raise DecryptionError("Fișierul e criptat cu altă cheie principală.")
    try:
        ss_x25519 = key.x25519.exchange(X25519PublicKey.from_public_bytes(eph_pk))
        kek = _kek(key.mlkem.decapsulate(ct), ss_x25519, ct, eph_pk, key.x25519.public_key().public_bytes_raw())
        dek = AESGCM(kek).decrypt(wrap_nonce, wrapped, MAGIC + key_id)
        return AESGCM(dek).decrypt(nonce, blob[HEADER:], header)
    except (InvalidTag, ValueError) as exc:
        raise DecryptionError("Fișierul a fost modificat sau cheia e greșită.") from exc


def _write(path: Path, data: bytes) -> Path:
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return path


def encrypt_file(src: str | os.PathLike, dst: str | os.PathLike | None = None, public: keys.PublicKey | None = None) -> Path:
    src = Path(src)
    return _write(Path(dst) if dst else src.with_name(src.name + SUFFIX), encrypt_bytes(src.read_bytes(), public))


def decrypt_file(src: str | os.PathLike, dst: str | os.PathLike | None = None, key: keys.MasterKey | None = None) -> Path:
    src = Path(src)
    default = src.with_name(src.name.removesuffix(SUFFIX) if src.name.endswith(SUFFIX) else src.name + ".dec")
    return _write(Path(dst) if dst else default, decrypt_bytes(src.read_bytes(), key))
