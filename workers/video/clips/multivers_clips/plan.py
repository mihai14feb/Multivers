"""Planul de tăiere: ce Reels se fac dintr-o înregistrare, cu ce cadru, și ce a blocat omul.

Planul e un fișier JSON cu versiune (`schema_version`). Se scrie înainte de randare și se completează după
(starea fiecărui clip, verificarea fișierului). La o nouă rulare pe aceeași înregistrare:
- un clip cu `locks.range` rămâne exact unde l-a pus omul; momentele noi care s-ar suprapune cu el cad;
- un clip cu `locks.crop` își păstrează cadrul, oricât s-ar schimba analiza.
Un plan făcut pentru altă înregistrare sau cu altă versiune nu se refolosește: se refuză, cu mesaj.

În plan nu intră cadre, fețe sau transcrieri: doar momente, numere și coduri de motiv.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .moments import Moment

SCHEMA_VERSION = 1
PLANNED, READY, REVIEW, FAILED = "PLANNED", "READY", "REVIEW", "FAILED"
CHUNK = 1 << 20


class PlanError(Exception):
    """Planul nu se poate folosi; mesajul spune de ce și ce e de făcut."""


@dataclass
class PlannedClip:
    id: str
    start: float
    end: float
    kind: str = ""
    score: float = 0.0
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    crop: dict | None = None            # CropDecision.to_dict()
    locks: dict = field(default_factory=lambda: {"range": False, "crop": False})
    status: str = PLANNED
    verification: dict | None = None
    output: str | None = None

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class Plan:
    mode: str
    source: dict
    settings: dict = field(default_factory=dict)
    clips: list[PlannedClip] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    schema_version: int = SCHEMA_VERSION
    updated_at: str = ""

    def clip(self, clip_id: str) -> PlannedClip:
        for item in self.clips:
            if item.id == clip_id:
                return item
        raise PlanError(f"Clipul {clip_id} nu e în plan. Clipurile din plan: {', '.join(c.id for c in self.clips) or 'niciunul'}.")

    def to_dict(self) -> dict:
        return asdict(self)


def clip_id(start: float, end: float) -> str:
    """Numele unui clip, din momentele lui: același interval are mereu același nume."""
    return f"c{round(start * 100):07d}-{round(end * 100):07d}"


def fingerprint(path: str | Path) -> dict:
    """Amprenta înregistrării: mărimea și SHA-256 pe primul și ultimul megaoctet (rapid și pe fișiere mari)."""
    path = Path(path)
    size = path.stat().st_size
    digest = hashlib.sha256(str(size).encode())
    with path.open("rb") as handle:
        digest.update(handle.read(CHUNK))
        if size > 2 * CHUNK:
            handle.seek(size - CHUNK)
            digest.update(handle.read(CHUNK))
    return {"name": path.name, "size": size, "sha256_edges": digest.hexdigest()}


def from_moments(moments: list[Moment]) -> list[PlannedClip]:
    return [PlannedClip(id=clip_id(m.start, m.end), start=round(m.start, 3), end=round(m.end, 3), kind=m.kind,
                        score=m.score, reasons=list(m.reasons), warnings=list(m.warnings)) for m in moments]


def merge_locked(old: Plan | None, fresh: Plan) -> Plan:
    """Planul nou, cu ce a blocat omul în cel vechi."""
    if old is None:
        return fresh
    if old.schema_version != SCHEMA_VERSION:
        raise PlanError(f"Planul salvat are versiunea {old.schema_version}, iar programul scrie versiunea {SCHEMA_VERSION}. "
                        "Mută planul vechi în altă parte și rulează din nou.")
    same = all(old.source.get(k) == fresh.source.get(k) for k in ("size", "sha256_edges"))
    if not same:
        raise PlanError("Planul salvat e pentru altă înregistrare (altă mărime sau alt conținut). "
                        "Alege alt fișier de plan sau șterge-l pe cel vechi.")
    kept = [c for c in old.clips if c.locks.get("range")]
    for clip in fresh.clips:
        if any(clip.start < k.end and k.start < clip.end for k in kept):
            fresh.notes.append(f"DROPPED_OVERLAPS_LOCKED:{clip.id}")
            continue
        previous = next((c for c in old.clips if c.id == clip.id), None)
        if previous is not None and previous.locks.get("crop") and previous.crop:
            clip.crop, clip.locks = previous.crop, {**clip.locks, "crop": True}
        kept.append(clip)
    fresh.clips = sorted(kept, key=lambda c: c.start)
    return fresh


def save(plan: Plan, path: str | Path) -> None:
    """Scrie planul întreg sau deloc (fișier temporar, apoi redenumire)."""
    path = Path(path)
    plan.updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def load(path: str | Path) -> Plan | None:
    """Planul salvat, sau None dacă nu există. Un plan stricat sau cu altă versiune e refuzat cu mesaj."""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        version = data["schema_version"]
    except (ValueError, KeyError, TypeError) as err:
        raise PlanError(f"Planul din {path.name} nu se poate citi ({type(err).__name__}). Mută-l și rulează din nou.") from err
    if version != SCHEMA_VERSION:
        raise PlanError(f"Planul din {path.name} are versiunea {version}; programul citește versiunea {SCHEMA_VERSION}.")
    try:
        clips = [PlannedClip(**c) for c in data.get("clips", [])]
        return Plan(mode=data["mode"], source=data["source"], settings=data.get("settings", {}), clips=clips,
                    notes=data.get("notes", []), schema_version=version, updated_at=data.get("updated_at", ""))
    except (KeyError, TypeError) as err:
        raise PlanError(f"Planul din {path.name} are câmpuri lipsă sau necunoscute ({err}).") from err
