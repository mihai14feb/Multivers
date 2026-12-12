"""Verifică dacă acest calculator poate randa clipuri. De rulat pe laptopul de demo, înainte de demo.

    python -m multivers_render.preflight                 # verifică programele, Redis și stocarea
    python -m multivers_render.preflight --pregateste    # în plus: pachetul web și browserul Remotion (o dată, cu internet)
    python -m multivers_render.preflight --randare       # în plus: randează un clip de probă de 2 secunde

Iese cu codul 1 dacă lipsește ceva obligatoriu.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from multivers_contracts import storage

from . import remotion

MIN_NODE = 18  # Remotion 4; recomandat 22
MIN_REDIS = (6, 2)  # RQ folosește LMOVE
ENC_MAGIC = b"MVPQ"

Check = tuple[str, Callable[[], str]]


class Problem(Exception):
    """Ceva obligatoriu lipsește. Mesajul spune ce să faci."""


class Warn(Exception):
    """Merge și așa, dar e bine de știut."""


def _version(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip().splitlines()[0]


def check_python() -> str:
    v = sys.version_info
    if v < (3, 12):
        raise Problem(f"Python {v.major}.{v.minor}: proiectul cere 3.12 sau mai nou.")
    return f"Python {v.major}.{v.minor}.{v.micro}"


def check_node() -> str:
    if shutil.which("node") is None:
        raise Problem(remotion.TOOLS["node"])
    version = _version(["node", "--version"])
    major = int(re.sub(r"\D", "", version.split(".")[0]) or 0)
    if major < MIN_NODE:
        raise Problem(f"Node {version} e prea vechi. Instalează Node 22.")
    if major < 22:
        raise Warn(f"Node {version} merge, dar proiectul e verificat pe Node 22.")
    return f"Node {version}"


def check_ffmpeg() -> str:
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise Problem(remotion.TOOLS[tool])
    return _version(["ffmpeg", "-version"]).split(" Copyright")[0]


def check_remotion() -> str:
    try:
        path = remotion.remotion_dir()
    except remotion.ToolMissing as err:
        raise Problem(str(err)) from err
    return f"Remotion instalat în {path}"


def check_browser() -> str:
    """Unde e browserul Remotion. Fără el, prima randare îl descarcă (cere internet)."""
    custom = os.environ.get("REMOTION_BROWSER_EXECUTABLE")
    if custom:
        if not Path(custom).is_file():
            raise Problem(f"REMOTION_BROWSER_EXECUTABLE arată spre {custom}, care nu există.")
        return f"Browser ales de tine: {custom}"
    for folder in remotion.browser_dirs():
        found = next((p for p in folder.rglob("chrome-headless-shell*") if p.is_file()), None) if folder.is_dir() else None
        if found is not None:
            return f"Browserul Remotion e în {folder}"
    raise Warn("Browserul Remotion nu e descărcat. Îl aduce „--pregateste” (cere internet) sau copierea folderului "
               "node_modules de pe un calculator pe care a fost descărcat.")


def check_stock() -> str:
    """Rezerva de filmări (Pixabay) pentru clipurile fără filmarea artistului."""
    from multivers_clips import StockError, query_for

    from .worker import make_stock

    stock = make_stock()
    local = len(stock.cached())
    if not stock.key:
        raise Warn(f"Fără PIXABAY_API_KEY în .env: clipurile fără filmarea artistului folosesc cele {local} filmări "
                   "descărcate deja sau fundalul simplu. Cheia: cont gratuit pe pixabay.com, apoi pixabay.com/api/docs.")
    try:
        hits = stock.search(query_for("slowed_reverb"))
    except StockError as err:
        raise Warn(f"{err} Rămân {local} filmări descărcate deja.") from err
    return f"Pixabay răspunde ({len(hits)} filmări pentru „{query_for('slowed_reverb')}”); {local} descărcate în {stock.dir}"


def check_redis() -> str:
    from redis import Redis

    url = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
    try:
        client = Redis.from_url(url, socket_connect_timeout=3)
        info = client.info("server")
    except Exception as err:
        raise Problem(f"Redis nu răspunde la {url} ({err}). Pornește-l (pe Windows: scripts\\windows\\porneste.cmd).") from err
    version = str(info.get("redis_version", "0"))
    parts = tuple(int(p) for p in version.split(".")[:2] if p.isdigit())
    if parts < MIN_REDIS:
        raise Problem(f"Redis {version} e prea vechi: RQ cere 6.2 sau mai nou.")
    return f"Redis {version} la {url}"


def check_video_workers() -> str:
    """Câte worker-e ascultă coada video. Două (de exemplu cel real și worker_demo.py) și-ar împărți job-urile."""
    from redis import Redis
    from rq import Queue, Worker

    client = Redis.from_url(os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0"), socket_connect_timeout=3)
    try:
        count = Worker.count(queue=Queue("video", connection=client))
    except Exception as err:
        raise Warn(f"Nu am putut număra worker-ele cozii video ({err}).") from err
    if count > 1:
        raise Problem(f"{count} worker-e ascultă coada video și își împart job-urile. Oprește-l pe cel simulat "
                      "(scripts/worker_demo.py) sau pornește-l fără coada video.")
    if count == 0:
        raise Warn("Niciun worker nu ascultă încă coada video. Pornește-l cu comanda din README.")
    return "Un singur worker ascultă coada video"


def check_storage() -> str:
    client = storage.make_client()
    root = getattr(client, "root", None)
    if root is None:
        return "Stocare S3 (nu verific conținutul)"
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if not os.access(root, os.W_OK):
        raise Problem(f"Nu pot scrie în {root}. Verifică drepturile folderului.")
    if not storage.encryption_enabled():
        encrypted = next((p for p in root.rglob("*") if p.is_file() and not p.name.endswith(".meta.json")
                          and p.open("rb").read(4) == ENC_MAGIC), None)
        if encrypted is not None:
            raise Problem(f"În stocare sunt fișiere criptate ({encrypted.name}), dar criptarea nu e activă aici. "
                          "Instalează-o în mediul worker-ului: uv pip install -e packages/pqcrypto")
        return f"Stocare pe disc în {root}, fișiere necriptate"
    return f"Stocare pe disc în {root}, criptată"


def check_prefetch() -> str:
    """Cu --pregateste: descarcă dinainte rezerva Pixabay, dacă există cheia."""
    from .worker import make_stock

    stock = make_stock()
    if not stock.key:
        raise Warn("Fără PIXABAY_API_KEY nu descarc rezerva de filmări.")
    ready = stock.prefetch()
    missing = [v for v, n in ready.items() if n == 0]
    if missing:
        raise Warn(f"Rezerva nu are filmări pentru: {', '.join(missing)}.")
    return f"Rezerva de filmări e pe disc: {len(stock.cached())} filmări în {stock.dir}"


def check_prepare() -> str:
    start = time.monotonic()
    done = remotion.prepare()
    return f"Pachetul web și browserul Remotion sunt pregătite ({time.monotonic() - start:.0f} s, {done['concurrency']} fire de randare)"


def check_render() -> str:
    with tempfile.TemporaryDirectory(prefix="mv-proba-") as tmp:
        work = Path(tmp)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                        "-i", "sine=f=110:d=2", "-ac", "2", str(work / "audio.wav")], check=True)
        props = {"audioUrl": "audio.wav", "videoUrl": "", "hookText": "clip de probă", "caption": "merge · gata de demo",
                 "durationSec": 2, "lang": "ro"}
        start = time.monotonic()
        remotion.render("HookMare", props, work, work / "proba.mp4")
        took = time.monotonic() - start
    return f"Clip de probă de 2 secunde, fără filmare, randat în {took:.0f} s. Cu filmare durează cam de două ori mai mult pe secundă de clip."


BASE: list[Check] = [
    ("Python", check_python), ("Node.js", check_node), ("ffmpeg", check_ffmpeg), ("Remotion", check_remotion),
    ("Browserul Remotion", check_browser), ("Rezerva Pixabay", check_stock),
    ("Redis", check_redis), ("Coada video", check_video_workers), ("Stocarea", check_storage),
]


def run(checks: list[Check], out: Callable[[str], None] = print) -> int:
    """Rulează verificările și scrie câte un rând pentru fiecare. Întoarce numărul de probleme."""
    problems = 0
    for name, check in checks:
        try:
            out(f"  OK      {name}: {check()}")
        except Warn as warn:
            out(f"  ATENȚIE {name}: {warn}")
        except Problem as problem:
            problems += 1
            out(f"  LIPSEȘTE {name}: {problem}")
        except Exception as err:  # o verificare stricată nu le oprește pe celelalte
            problems += 1
            out(f"  EROARE  {name}: {err}")
    return problems


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Verifică dacă acest calculator poate randa clipuri Multivers.")
    parser.add_argument("--pregateste", action="store_true", help="Pregătește pachetul web și browserul Remotion.")
    parser.add_argument("--randare", action="store_true", help="Randează un clip de probă de 2 secunde.")
    args = parser.parse_args(argv)

    checks = list(BASE)
    if args.pregateste or args.randare:
        checks.append(("Pregătirea Remotion", check_prepare))
    if args.pregateste:
        checks.append(("Rezerva descărcată dinainte", check_prefetch))
    if args.randare:
        checks.append(("Randarea de probă", check_render))

    print("Verific worker-ul video:")
    problems = run(checks)
    if problems == 0:
        print("Totul e în regulă.")
    else:
        count = "O problemă" if problems == 1 else f"{problems} probleme"
        print(f"{count} de rezolvat: vezi rândurile cu LIPSEȘTE sau EROARE.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
