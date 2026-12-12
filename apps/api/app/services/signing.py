"""Semnăturile ML-DSA-65, prin biblioteca Anei (packages/pqcrypto), când e instalată.

Ce așteaptă API-ul de la ea:
    multivers_pqcrypto.sign.sign(message: bytes) -> tuple[bytes, str]      # semnătura, id-ul cheii
    multivers_pqcrypto.sign.verify(message: bytes, signature: bytes, key_id: str) -> bool
Până e gata, aprobările se salvează nesemnate (signature = None).
"""

import base64
import logging

log = logging.getLogger("multivers.signing")

try:
    from multivers_pqcrypto import sign as _sign  # type: ignore
except ImportError:  # pragma: no cover - depinde de mediu
    _sign = None


def available() -> bool:
    return _sign is not None


def sign(message: bytes) -> tuple[str | None, str | None]:
    if _sign is None:
        return None, None
    try:
        signature, key_id = _sign.sign(message)
        return base64.b64encode(signature).decode(), key_id
    except Exception as exc:
        log.error("Semnarea ML-DSA a eșuat: %s", exc)
        return None, None


def verify(message: bytes, signature_b64: str, key_id: str) -> bool:
    if _sign is None:
        return False
    return bool(_sign.verify(message, base64.b64decode(signature_b64), key_id))
