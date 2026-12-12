import base64
import hashlib
import json
import os
import secrets
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey, MLKEM768PublicKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey

ENV = "MULTIVERS_MASTER_KEY_PATH"
DEFAULT_PATH = "data/keys/multivers_master_key"
FORMAT = "multivers-master-key/1"


@dataclass(frozen=True)
class PublicKey:
    x25519: X25519PublicKey
    mlkem: MLKEM768PublicKey

    @property
    def key_id(self) -> str:
        return hashlib.sha256(self.x25519.public_bytes_raw() + self.mlkem.public_bytes_raw()).hexdigest()[:16]


@dataclass(frozen=True)
class MasterKey:
    x25519: X25519PrivateKey
    mlkem: MLKEM768PrivateKey
    mldsa_seed: bytes

    @property
    def public(self) -> PublicKey:
        return PublicKey(self.x25519.public_key(), self.mlkem.public_key())

    @property
    def key_id(self) -> str:
        return self.public.key_id


def generate() -> MasterKey:
    return MasterKey(X25519PrivateKey.generate(), MLKEM768PrivateKey.from_seed_bytes(secrets.token_bytes(64)), secrets.token_bytes(32))


def to_bytes(key: MasterKey) -> bytes:
    b64 = lambda b: base64.b64encode(b).decode()
    return json.dumps({"format": FORMAT, "x25519": b64(key.x25519.private_bytes_raw()),
                       "mlkem768_seed": b64(key.mlkem.private_bytes_raw()), "mldsa65_seed": b64(key.mldsa_seed)}).encode()


def from_bytes(raw: bytes) -> MasterKey:
    try:
        d = json.loads(raw)
        if d.get("format") != FORMAT:
            raise ValueError
        return MasterKey(X25519PrivateKey.from_private_bytes(base64.b64decode(d["x25519"])),
                         MLKEM768PrivateKey.from_seed_bytes(base64.b64decode(d["mlkem768_seed"])),
                         base64.b64decode(d["mldsa65_seed"]))
    except Exception as exc:
        raise ValueError("Fișierul cheii principale e stricat sau nu e o cheie Multivers.") from exc


def repo_root() -> Path:
    cwd = Path.cwd().resolve()
    for folder in (cwd, *cwd.parents, *Path(__file__).resolve().parents):
        if (folder / "AGENTS.md").is_file():
            return folder
    return cwd


def key_path(value: str | os.PathLike | None = None) -> Path:
    path = Path(value or os.environ.get(ENV) or DEFAULT_PATH).expanduser()
    return path if path.is_absolute() else repo_root() / path


def save(key: MasterKey, path: Path) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(to_bytes(key))
    try:
        os.link(tmp, path)
        return True
    except FileExistsError:
        return False
    except OSError:
        try:
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                f.write(to_bytes(key))
            return True
        except FileExistsError:
            return False
    finally:
        tmp.unlink(missing_ok=True)


def load_or_create(path: str | os.PathLike | None = None) -> MasterKey:
    p = key_path(path)
    if not p.is_file():
        save(generate(), p)
    return from_bytes(p.read_bytes())


@cache
def _cached(path: Path) -> MasterKey:
    return load_or_create(path)


def master_key() -> MasterKey:
    return _cached(key_path())
