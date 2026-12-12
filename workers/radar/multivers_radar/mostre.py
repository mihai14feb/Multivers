from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from multivers_contracts.storage import repo_root

from .match import fingerprint, to_pct
from .metadata import plain

FRAME_SEC = 4096 / 3 / 11025
WINDOW = 40
STEP = 8
SLACK = 3
MIN_PCT = 55.0
MIN_SEC = 4.0
LIBRARY = Path("data/radar/mostre")


@dataclass
class Sample:
    ref_id: str
    title: str
    artist: str
    licensed: bool
    start_sec: float
    end_sec: float
    ref_start_sec: float
    pct: float

    def as_dict(self) -> dict:
        return asdict(self)


def library_dir() -> Path:
    return LIBRARY if LIBRARY.is_absolute() else repo_root() / LIBRARY


def load_library(*folders: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for f in folders if f.exists() for p in sorted(f.glob("*.json"))]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", plain(text)).strip("_") or "mostra"


def add(path: Path | str, title: str, artist: str, licensed: bool, folder: Path | None = None) -> dict:
    folder = folder or library_dir()
    folder.mkdir(parents=True, exist_ok=True)
    entry = {"id": f"mst_{slug(artist)}_{slug(title)}", "title": title, "artist": artist, "licensed": licensed,
             "fingerprint": fingerprint(path, 0, None)}
    (folder / f"{entry['id']}.json").write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
    return entry


def hits(master: Sequence[int], ref: Sequence[int]) -> list[tuple[int, int, float]]:
    m, r = np.asarray(master, dtype=np.uint32), np.asarray(ref, dtype=np.uint32)
    if len(m) < WINDOW or len(r) < WINDOW:
        return []
    view = np.lib.stride_tricks.sliding_window_view(r, WINDOW)
    out = []
    for start in range(0, len(m) - WINDOW + 1, STEP):
        errors = np.bitwise_count(view ^ m[start : start + WINDOW]).sum(axis=1)
        i = int(errors.argmin())
        pct = to_pct(1 - int(errors[i]) / (32 * WINDOW))
        if pct >= MIN_PCT:
            out.append((start, i, pct))
    return out


def segments(found: list[tuple[int, int, float]]) -> list[tuple[int, int, int, float]]:
    runs: list[list[tuple[int, int, float]]] = []
    for h in found:
        last = runs[-1][-1] if runs else None
        if last and h[0] - last[0] <= STEP and abs((h[1] - h[0]) - (last[1] - last[0])) <= SLACK:
            runs[-1].append(h)
        else:
            runs.append([h])
    segs = sorted(((r[0][0], r[-1][0] + WINDOW, r[0][1], round(sum(x[2] for x in r) / len(r), 1)) for r in runs), key=lambda s: (-(s[1] - s[0]), -s[3]))
    kept: list[tuple[int, int, int, float]] = []
    for s in segs:
        if all(s[1] <= k[0] or s[0] >= k[1] for k in kept):
            kept.append(s)
    return sorted(kept)


def find(master: Sequence[int], library: Sequence[dict], skip: Sequence[str] = ()) -> list[Sample]:
    out = []
    for ref in library:
        if ref["id"] in skip:
            continue
        for start, end, ref_start, pct in segments(hits(master, ref["fingerprint"])):
            if (end - start) * FRAME_SEC >= MIN_SEC:
                out.append(Sample(ref["id"], ref["title"], ref["artist"], bool(ref.get("licensed")), round(start * FRAME_SEC, 1),
                                  round(end * FRAME_SEC, 1), round(ref_start * FRAME_SEC, 1), pct))
    return sorted(out, key=lambda s: s.start_sec)
