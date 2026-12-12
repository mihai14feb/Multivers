"""Toate testele din repo, cu o singură comandă (propunerea P-VERIF-1 din docs/echipa/DIRECTIVE.md).

Rulează testele fiecărei zone care are cod și dependențele instalate în mediul curent. O zonă
fără dependențe e sărită, cu motivul, nu picată: așa merge și pe un calculator care are doar
API-ul instalat. La final scrie un tabel, iar codul de ieșire e 1 dacă a picat ceva.

    python scripts/teste.py              # tot ce se poate rula aici
    python scripts/teste.py --cu-web     # și testele, typecheck-ul interfeței (cere npm install în apps/web)
Pe Windows: dublu-click pe scripts\\windows\\teste.cmd.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# zona, folderul, modulul fără de care testele nu au sens
PYTHON = [
    ("contract", "packages/contracts", "multivers_contracts"),
    ("pqcrypto", "packages/pqcrypto", "multivers_pqcrypto"),
    ("api", "apps/api", "app"),
    ("audio", "workers/audio", "multivers_audio"),
    ("radar", "workers/radar", "multivers_radar"),
    ("video: clips", "workers/video/clips", "multivers_clips"),
    ("video: render", "workers/video/render", "multivers_render"),
]
NODE = [
    ("video: remotion", "workers/video/remotion", ["test"]),
    ("web", "apps/web", ["test", "typecheck"]),
]


def instalat(modul: str, folder: Path) -> bool:
    if modul == "app":  # API-ul se rulează din folderul lui
        return importlib.util.find_spec("fastapi") is not None and (folder / "app").is_dir()
    return importlib.util.find_spec(modul) is not None


def ultima_linie(text: str) -> str:
    linii = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    return linii[-1][:110] if linii else ""


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Toate testele din repo.")
    ap.add_argument("--cu-web", action="store_true", help="Rulează și testele Node (Remotion, interfața).")
    args = ap.parse_args()
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    rezultate: list[tuple[str, str, str]] = []

    for nume, rel, modul in PYTHON:
        folder = ROOT / rel
        if not (folder / "tests").is_dir():
            rezultate.append((nume, "--", "fără teste în repo"))
            continue
        if not instalat(modul, folder):
            rezultate.append((nume, "--", f"sărit: {modul} nu e instalat în acest mediu"))
            continue
        t0 = time.time()
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=folder, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        rezultate.append((nume, "OK" if r.returncode == 0 else "NU", f"{ultima_linie(r.stdout + r.stderr)} ({time.time() - t0:.0f} s)"))
        print(f"{rezultate[-1][1]:3} {nume}", flush=True)

    if args.cu_web:
        npm = shutil.which("npm")
        for nume, rel, scripturi in NODE:
            folder = ROOT / rel
            if not (folder / "package.json").is_file():
                rezultate.append((nume, "--", "nu e în repo"))
                continue
            if not npm or not (folder / "node_modules").is_dir():
                rezultate.append((nume, "--", "sărit: lipsește npm sau npm install"))
                continue
            for s in scripturi:
                r = subprocess.run([npm, "run", "-s", s], cwd=folder, env=env, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                rezultate.append((f"{nume}: {s}", "OK" if r.returncode == 0 else "NU", ultima_linie(r.stdout + r.stderr)))
                print(f"{rezultate[-1][1]:3} {nume}: {s}", flush=True)

    print("\n| Zonă | Rezultat | Detalii |\n| --- | --- | --- |")
    for nume, stare, detalii in rezultate:
        print(f"| {nume} | {stare} | {detalii} |")
    picate = [n for n, s, _ in rezultate if s == "NU"]
    print("\nToate testele rulate au trecut." if not picate else f"\nAu picat: {', '.join(picate)}.")
    return 1 if picate else 0


if __name__ == "__main__":
    sys.exit(main())
