"""Citirea și scrierea fișierelor în MinIO, la fel în API și în toate worker-ele.

Fișierele se criptează cu `packages/pqcrypto` (ML-KEM-768 + X25519) când biblioteca e
instalată. Un obiect criptat are metadata `mv-enc: pq1`, deci fișierele vechi,
necriptate, se citesc în continuare. Fără pqcrypto, totul merge în clar: demo-ul nu
depinde de ea.

Folosire (clientul e `minio.Minio`, creat de fiecare serviciu):

    from multivers_contracts.storage import put_bytes, get_bytes
    put_bytes(client, "multivers", "tracks/trk_1/variants/sped_up.wav", data, "audio/wav")
    data = get_bytes(client, "multivers", "tracks/trk_1/master.wav")
"""

import io
import os
from typing import Any

ENC_META = "mv-enc"
ENC_VALUE = "pq1"

try:  # biblioteca Anei; opțională până e gata
    from multivers_pqcrypto import envelope as _envelope  # type: ignore
except ImportError:  # pragma: no cover - depinde de mediu
    _envelope = None


def encryption_enabled() -> bool:
    return _envelope is not None and os.environ.get("MULTIVERS_ENCRYPT", "1") != "0"


def put_bytes(client: Any, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
    metadata = {}
    if encryption_enabled():
        data = _envelope.encrypt_bytes(data)
        metadata[ENC_META] = ENC_VALUE
    client.put_object(bucket, key, io.BytesIO(data), len(data), content_type=content_type, metadata=metadata)


def get_bytes(client: Any, bucket: str, key: str) -> bytes:
    stat = client.stat_object(bucket, key)
    meta = {k.lower(): v for k, v in (stat.metadata or {}).items()}
    encrypted = meta.get(f"x-amz-meta-{ENC_META}") == ENC_VALUE or meta.get(ENC_META) == ENC_VALUE
    response = client.get_object(bucket, key)
    try:
        data = response.read()
    finally:
        response.close()
        response.release_conn()
    if encrypted:
        if _envelope is None:
            raise RuntimeError(f"{key} e criptat, dar multivers_pqcrypto nu e instalat.")
        data = _envelope.decrypt_bytes(data)
    return data


def content_type_of(stat: Any) -> str:
    return getattr(stat, "content_type", None) or "application/octet-stream"
