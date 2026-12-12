import base64
import hashlib
import json
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import keys, sign

FORMAT = "multivers-pasaport/1"
FIELDS = ("track_id", "track_title", "variant_id", "variant_type", "title", "isrc", "release_id")


@dataclass
class Verdict:
    checks: list[tuple[str, bool, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.checks) and all(c[1] for c in self.checks)

    def add(self, label: str, ok: bool, detail: str = "") -> bool:
        self.checks.append((label, ok, detail))
        return ok


def canonical(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def issue(info: dict, audio: bytes, approval: dict, manifest: bytes | None = None, key: keys.MasterKey | None = None) -> dict:
    missing = [f for f in FIELDS if not info.get(f)]
    if missing:
        raise ValueError(f"Pașaportului îi lipsește: {', '.join(missing)}.")
    body = {"format": FORMAT, "id": f"psp_{secrets.token_hex(8)}", **{f: info[f] for f in FIELDS},
            "audio_sha256": sha256(audio), "manifest_sha256": sha256(manifest) if manifest is not None else None,
            "approval": {k: approval[k] for k in ("token", "message", "signature", "key_id")},
            "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "public_key": base64.b64encode(sign.public_key(key)).decode()}
    signature, key_id = sign.sign(canonical(body), key)
    return {**body, "key_id": key_id, "signature": base64.b64encode(signature).decode()}


def _b64(value) -> bytes:
    return base64.b64decode(value or "", validate=True)


def verify(passport: dict, audio: bytes | None = None, trusted: bytes | None = None, key: keys.MasterKey | None = None) -> Verdict:
    v = Verdict()
    trusted = trusted or sign.public_key(key)
    try:
        body = {k: val for k, val in passport.items() if k not in ("key_id", "signature")}
        if not v.add("Format", passport.get("format") == FORMAT, passport.get("format") or "lipsă"):
            return v
        v.add("Cheia label-ului", _b64(passport["public_key"]) == trusted and passport["key_id"] == sign.key_id_of(trusted),
              passport["key_id"])
        v.add("Semnătura pașaportului (ML-DSA-65)", sign.verify(canonical(body), _b64(passport["signature"]), passport["key_id"], public=trusted))
        a = passport["approval"]
        message = _b64(a["message"])
        signed = sign.verify(message, _b64(a["signature"]), a["key_id"], public=trusted)
        decided = json.loads(message) if signed else {}
        item = next((i for i in decided.get("items", []) if i.get("variant_id") == passport["variant_id"]), {})
        v.add("Semnătura aprobării (ML-DSA-65)", signed, a["token"])
        v.add("Aprobată de artist", item.get("decision") == "approved" and decided.get("track_id") == passport["track_id"],
              decided.get("submitted_at") or "")
        if audio is not None:
            v.add("Fișierul audio", sha256(audio) == passport["audio_sha256"], passport["audio_sha256"][:16])
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        v.add("Structura pașaportului", False, type(exc).__name__)
    return v
