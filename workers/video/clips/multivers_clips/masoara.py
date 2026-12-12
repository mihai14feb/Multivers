"""Măsoară încadrarea pe calculatorul acesta: cât durează și ce hotărăște.

    python -m multivers_clips.masoara                    # pe două filmări de probă făcute pe loc (30 s, 1920 × 1080)
    python -m multivers_clips.masoara filmare.mp4 ...    # pe filmările tale

Prima rulare pe un fișier e „la rece” (pornește și detectorul de fețe); următoarele sunt „la cald”.
Ținta din cerință: sub 1 secundă la cald pentru 30 de secunde de 1080p.
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .framing import decide_crop, keyframe_times


def sample(path: Path, gop: int) -> Path:
    """30 s de miră în mișcare, 1920 × 1080; `gop` = din câte în câte cadre vine un cadru-cheie."""
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=30",
                    "-g", str(gop), "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def measure(path: Path, runs: int = 5) -> dict:
    times = []
    for _ in range(runs + 1):
        started = time.perf_counter()
        decision = decide_crop(path)
        times.append(time.perf_counter() - started)
    return {"file": path.name, "keyframes": len(keyframe_times(path)), "cold_sec": round(times[0], 2),
            "warm_median_sec": round(statistics.median(times[1:]), 2), "warm_max_sec": round(max(times[1:]), 2),
            "status": decision.status, "source": decision.source, "center": round(decision.center, 4),
            "samples": decision.evidence.get("samples"), "face_samples": decision.evidence.get("face_samples")}


def run(argv: list[str] | None = None) -> int:
    paths = [Path(p) for p in (sys.argv[1:] if argv is None else argv)]
    with tempfile.TemporaryDirectory(prefix="mv-masoara-") as tmp:
        if not paths:
            paths = [sample(Path(tmp) / "cadre_cheie_rare.mp4", 250), sample(Path(tmp) / "cadre_cheie_dese.mp4", 30)]
        rows = [measure(p) for p in paths]
    print(json.dumps({"cores": os.cpu_count(), "target_warm_sec": 1.0, "results": rows}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
