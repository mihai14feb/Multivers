import hashlib
from functools import cache

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey

from . import keys


@cache
def _private(seed: bytes) -> MLDSA65PrivateKey:
    return MLDSA65PrivateKey.from_seed_bytes(seed)


def key_id_of(public: bytes) -> str:
    return "mldsa65:" + hashlib.sha256(public).hexdigest()[:16]


def public_key(key: keys.MasterKey | None = None) -> bytes:
    return _private((key or keys.master_key()).mldsa_seed).public_key().public_bytes_raw()


def sign(message: bytes, key: keys.MasterKey | None = None) -> tuple[bytes, str]:
    priv = _private((key or keys.master_key()).mldsa_seed)
    return priv.sign(bytes(message)), key_id_of(priv.public_key().public_bytes_raw())


def verify(message: bytes, signature: bytes, key_id: str, key: keys.MasterKey | None = None, public: bytes | None = None) -> bool:
    public = public or public_key(key)
    if key_id != key_id_of(public):
        return False
    try:
        MLDSA65PublicKey.from_public_bytes(public).verify(bytes(signature), bytes(message))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False
