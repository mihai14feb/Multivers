"""Citirea și scrierea fișierelor, la fel în API și în toate worker-ele.

Două feluri de stocare, alese din `MULTIVERS_STORAGE`:
- `local` (implicit): fișierele stau pe disc, în `MULTIVERS_STORAGE_DIR`
  (implicit `data/obiecte` din rădăcina repo-ului). Merge când API-ul și worker-ele
  rulează pe același calculator, cum e la demo.
- `s3`: un server compatibil S3 (SeaweedFS, Garage, MinIO), cu `MINIO_ENDPOINT`,
  `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`. Pentru worker-e pe alte calculatoare.

Fișierele se criptează cu `packages/pqcrypto` (ML-KEM-768 + X25519) când biblioteca e
instalată. Un obiect criptat are metadata `mv-enc: pq1`, deci fișierele vechi,
necriptate, se citesc în continuare. Fără pqcrypto, totul merge în clar: demo-ul nu
depinde de ea.

Folosire:

    from multivers_contracts.storage import make_client, bucket_name, put_bytes, get_bytes
    client, bucket = make_client(), bucket_name()
    put_bytes(client, bucket, "tracks/trk_1/variants/sped_up.wav", data, "audio/wav")
    data = get_bytes(client, bucket, "tracks/trk_1/master.wav")
"""

import io
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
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


# --------------------------------------------------------------------------- stocarea pe disc

_META_SUFFIX = ".meta.json"


@dataclass
class LocalStat:
    size: int
    content_type: str
    metadata: dict[str, str] = field(default_factory=dict)


class _LocalResponse:
    def __init__(self, data: bytes):
        self._data = data

    def read(self) -> bytes:
        return self._data

    def close(self) -> None:
        pass

    def release_conn(self) -> None:
        pass


class LocalClient:
    """Stocare pe disc, cu metodele lui `minio.Minio` folosite de `put_bytes` și `get_bytes`.

    Un obiect e fișierul `<rădăcină>/<bucket>/<cheie>`, cu tipul și metadata alături,
    în `<cheie>.meta.json`. Cheile cu `..`, căi absolute sau backslash sunt refuzate,
    ca nimeni să nu scrie în afara folderului.
    """

    def __init__(self, root: str | os.PathLike):
        self.root = Path(root).resolve()

    def _bucket_dir(self, bucket: str) -> Path:
        if not bucket or any(c in bucket for c in "/\\:") or bucket in (".", ".."):
            raise ValueError(f"Nume de bucket invalid: {bucket!r}")
        return self.root / bucket

    def _path(self, bucket: str, key: str) -> Path:
        parts = key.split("/")
        if (not key or "\\" in key or ":" in key or key.endswith(_META_SUFFIX) or key.endswith(".tmp")
                or any(p in ("", ".", "..") for p in parts)):
            raise ValueError(f"Cheie de fișier invalidă: {key!r}")
        base = self._bucket_dir(bucket)
        path = base.joinpath(*parts)
        if not path.resolve().is_relative_to(base.resolve()):
            raise ValueError(f"Cheie de fișier invalidă: {key!r}")
        return path

    @staticmethod
    def _meta_path(path: Path) -> Path:
        return path.with_name(path.name + _META_SUFFIX)

    def bucket_exists(self, bucket: str) -> bool:
        return self._bucket_dir(bucket).is_dir()

    def make_bucket(self, bucket: str) -> None:
        self._bucket_dir(bucket).mkdir(parents=True, exist_ok=True)

    def put_object(self, bucket: str, key: str, data: Any, length: int,
                   content_type: str = "application/octet-stream", metadata: dict | None = None) -> None:
        path = self._path(bucket, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = data.read(length) if length >= 0 else data.read()
        meta = {"content_type": content_type, "metadata": dict(metadata or {})}
        _atomic_write(self._meta_path(path), json.dumps(meta).encode())
        _atomic_write(path, payload)

    def stat_object(self, bucket: str, key: str) -> LocalStat:
        path = self._path(bucket, key)
        if not path.is_file():
            raise FileNotFoundError(f"{bucket}/{key} nu există în stocare.")
        meta_path = self._meta_path(path)
        meta = json.loads(meta_path.read_text()) if meta_path.is_file() else {}
        return LocalStat(size=path.stat().st_size,
                         content_type=meta.get("content_type") or "application/octet-stream",
                         metadata=meta.get("metadata") or {})

    def get_object(self, bucket: str, key: str) -> _LocalResponse:
        path = self._path(bucket, key)
        if not path.is_file():
            raise FileNotFoundError(f"{bucket}/{key} nu există în stocare.")
        return _LocalResponse(path.read_bytes())


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: alt proces tocmai citește fișierul vechi
            if attempt == 19:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.1)


# --------------------------------------------------------------------------- alegerea stocării


def repo_root(start: str | os.PathLike | None = None) -> Path:
    """Folderul cu AGENTS.md, căutat în sus de la `start` (implicit folderul curent)."""
    here = Path(start or os.getcwd()).resolve()
    # întâi de la folderul curent; apoi de la acest fișier, pentru procesele pornite din afara repo-ului
    package = Path(__file__).resolve().parent
    for folder in (here, *here.parents, *(() if start else package.parents)):
        if (folder / "AGENTS.md").is_file():
            return folder
    return here


def storage_dir(value: str | None = None) -> Path:
    """`MULTIVERS_STORAGE_DIR`; o cale relativă pornește din rădăcina repo-ului."""
    raw = value or os.environ.get("MULTIVERS_STORAGE_DIR") or "data/obiecte"
    path = Path(raw)
    return path if path.is_absolute() else repo_root() / path


def bucket_name() -> str:
    return os.environ.get("MINIO_BUCKET") or "multivers"


def make_client(backend: str | None = None, directory: str | None = None, endpoint: str | None = None,
                access_key: str | None = None, secret_key: str | None = None, secure: bool | None = None) -> Any:
    """Clientul de stocare. Fără argumente, citește variabilele de mediu."""
    backend = (backend or os.environ.get("MULTIVERS_STORAGE") or "local").strip().lower()
    if backend == "local":
        return LocalClient(storage_dir(directory))
    if backend == "s3":
        from minio import Minio

        if secure is None:
            secure = os.environ.get("MINIO_SECURE", "false").lower() in ("1", "true", "yes")
        return Minio(endpoint or os.environ.get("MINIO_ENDPOINT", "localhost:9000"),
                     access_key=access_key or os.environ.get("MINIO_ACCESS_KEY"),
                     secret_key=secret_key or os.environ.get("MINIO_SECRET_KEY"), secure=secure)
    raise ValueError(f"MULTIVERS_STORAGE={backend!r} nu există. Folosește „local” sau „s3”.")
