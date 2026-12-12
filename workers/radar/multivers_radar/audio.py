from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from multivers_contracts.storage import repo_root

from .match import RATES, FingerprintError, Fingerprint, ffmpeg_path, match_pct
from .speed import Reference, best_match, reference_key

CLIP_SEC = 30
SKIP_INTRO_SEC = 30
# Câte videouri noi descarcă o scanare și cât durează cel mult; pe laptopul de demo se pot mări din .env.
MAX_VIDEOS = int(os.environ.get("MULTIVERS_RADAR_DESCARCARI", "10"))
BUDGET_SEC = float(os.environ.get("MULTIVERS_RADAR_SECUNDE", "60"))
# O descărcare începută mai are atât după limita scanării: YouTube dă bucata cam la viteza de redare (30-50 s),
# iar una oprită la 95 % ar fi luată de la zero data viitoare. Scorul ei se salvează și îl vede scanarea următoare.
GRACE_SEC = 45.0
WORKERS = int(os.environ.get("MULTIVERS_RADAR_FIRE", "6"))
AUDIO_WEIGHT = 0.7
# De la acest scor în sus, sunetul confirmă varianta. Măsurat pe 27 de bucăți reale („Rampampam”): variantele
# aceleiași înregistrări ies între 43 și 89 %, alte înregistrări (remixuri cu aceeași voce) cel mult 32 %.
AUDIO_MIN_PCT = 40.0
# Sub acest scor, după ce am încercat orice înălțime și orice tempo, e altă înregistrare: iese din listă.
AUDIO_OTHER_PCT = 10.0
CONFIRMED_FLOOR = 90.0
SCORES_FILE = "scoruri.json"
# se schimbă când se schimbă felul în care se calculează scorul, ca scorurile vechi să nu mai fie folosite
SCORE_VERSION = "v2"
AUDIO_DIR = Path("data/radar/audio")
EXTS = (".m4a", ".webm", ".opus", ".mp3", ".ogg", ".wav")

Download = Callable[[str, float, Path, float], Path | None]


@dataclass
class Target:
    youtube_id: str
    duration_sec: float | None
    speed: float | None


@cache
def chromaprint_available() -> bool:
    try:
        out = subprocess.run([ffmpeg_path(), "-hide_banner", "-muxers"], capture_output=True, text=True, timeout=10)
    except (FingerprintError, OSError, subprocess.SubprocessError):
        return False
    return "chromaprint" in out.stdout


def js_args() -> list[str]:
    """YouTube cere un motor JavaScript pentru semnături; fără el, yt-dlp primește 403.

    yt-dlp pornește singur doar Deno. Node trebuie cerut; scripturile EJS vin din pachetul yt-dlp-ejs
    sau, dacă lipsește, de pe GitHub.
    """
    if shutil.which("deno"):
        args = []
    elif shutil.which("node"):
        args = ["--js-runtimes", "node"]
    else:
        return []
    if importlib.util.find_spec("yt_dlp_ejs") is None:
        args += ["--remote-components", "ejs:github"]
    return args


def ytdlp_cmd() -> list[str] | None:
    if path := shutil.which("yt-dlp"):
        return [path, *js_args()]
    if importlib.util.find_spec("yt_dlp"):
        return [sys.executable, "-m", "yt_dlp", *js_args()]
    return None


def audio_dir() -> Path:
    return AUDIO_DIR if AUDIO_DIR.is_absolute() else repo_root() / AUDIO_DIR


def clip_start(duration_sec: float | None) -> float:
    return SKIP_INTRO_SEC if duration_sec and duration_sec >= SKIP_INTRO_SEC + CLIP_SEC else 0


def cached_clip(folder: Path, youtube_id: str) -> Path | None:
    return next((p for p in folder.glob(f"{youtube_id}.*") if p.suffix in EXTS and p.stat().st_size > 0), None)


def download(youtube_id: str, start: float, folder: Path, timeout: float) -> Path | None:
    cmd = ytdlp_cmd()
    if cmd is None or timeout <= 1:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    cmd += [
        "--quiet",
        "--no-warnings",
        "--no-playlist",
        "--no-progress",
        "-f",
        "bestaudio/best",
        "--download-sections",
        f"*{start:g}-{start + CLIP_SEC:g}",
        "--socket-timeout",
        "10",
        "-o",
        str(folder / f"{youtube_id}.%(ext)s"),
        f"https://www.youtube.com/watch?v={youtube_id}",
    ]
    try:
        subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return cached_clip(folder, youtube_id)


def rates_near(speed: float | None) -> list[float]:
    if speed is None:
        return list(RATES)
    return sorted(RATES, key=lambda r: abs(r - speed))[:4]


def as_reference(reference: Reference | Fingerprint) -> Reference:
    return reference if isinstance(reference, Reference) else Reference(reference)


def score_tag(reference: Reference) -> str:
    return f"{SCORE_VERSION}:{hashlib.sha1(','.join(map(str, reference.fingerprint)).encode()).hexdigest()[:12]}"


def confirm_one(
    target: Target, reference: Reference | Fingerprint, folder: Path, deadline: float, fetch: Download
) -> float | None:
    reference = as_reference(reference)
    path = cached_clip(folder, target.youtube_id) or fetch(
        target.youtube_id, clip_start(target.duration_sec), folder, deadline - time.monotonic()
    )
    if path is None or time.monotonic() > deadline:
        return None
    try:
        if reference.spectrum is None:  # fără spectrul masterului rămâne grila veche de viteze
            pct = match_pct(reference.fingerprint, path, 0, CLIP_SEC, rates_near(target.speed))[0]
        else:
            pct = best_match(reference, path, target.speed, 0, CLIP_SEC).pct
    except FingerprintError:
        path.unlink(missing_ok=True)  # descărcare ruptă: la scanarea următoare se ia din nou
        return None
    # Se salvează pe loc: dacă scanarea a ajuns între timp la limita de timp, scorul rămâne pentru următoarea.
    remember_score(folder, f"{target.youtube_id}:{score_tag(reference)}", pct)
    return pct


def confirm(
    targets: Sequence[Target],
    master_key: str,
    budget_sec: float = BUDGET_SEC,
    fetch: Download = download,
    reference: Reference | Fingerprint | None = None,
    folder: Path | None = None,
    grace_sec: float = GRACE_SEC,
) -> dict[str, float]:
    if not targets or not chromaprint_available() or (fetch is download and ytdlp_cmd() is None):
        return {}
    deadline = time.monotonic() + budget_sec
    try:
        reference = as_reference(reference) if reference is not None else reference_key(master_key)
    except Exception:
        return {}
    folder = folder or audio_dir()
    # Un scor calculat o dată nu se mai calculează: pe Windows, amprentele unei bucăți durează câteva secunde.
    tag = score_tag(reference)
    known = load_scores(folder)
    out = {t.youtube_id: known[k] for t in targets if (k := f"{t.youtube_id}:{tag}") in known}
    with _busy_lock:  # ce a rămas în lucru de la scanarea dinainte nu se pornește a doua oară
        todo = [t for t in targets if t.youtube_id not in out and (str(folder), t.youtube_id) not in _busy]
        # Din rest: ce e deja descărcat se ascultă mereu; se descarcă cel mult MAX_VIDEOS noi.
        # Așa fiecare scanare mai ascultă zece videouri noi, până le aude pe toate.
        ready = [t for t in todo if cached_clip(folder, t.youtube_id)]
        fresh = [t for t in todo if not cached_clip(folder, t.youtube_id)][:MAX_VIDEOS]
        _busy.update((str(folder), t.youtube_id) for t in ready + fresh)

    def work(target: Target) -> float | None:
        try:
            return confirm_one(target, reference, folder, deadline + grace_sec, fetch)
        finally:
            with _busy_lock:
                _busy.discard((str(folder), target.youtube_id))

    pool = ThreadPoolExecutor(max_workers=WORKERS)
    jobs = {pool.submit(work, t): t.youtube_id for t in ready + fresh}
    done, _ = wait(jobs, timeout=max(0.0, deadline - time.monotonic()))
    pool.shutdown(wait=False, cancel_futures=True)  # cele începute continuă în fundal, până la limita cu răgaz
    with _busy_lock:
        _busy.difference_update((str(folder), jobs[f]) for f in jobs if f.cancelled())
    new = {jobs[f]: r for f in done if not f.exception() and (r := f.result()) is not None}
    return {**out, **new}


def load_scores(folder: Path) -> dict[str, float]:
    try:
        return json.loads((folder / SCORES_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_scores(folder: Path, scores: dict[str, float]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f"{SCORES_FILE}.tmp"
    tmp.write_text(json.dumps(scores), encoding="utf-8")
    tmp.replace(folder / SCORES_FILE)


_scores_lock = threading.Lock()
_busy: set[tuple[str, str]] = set()  # (folder, youtube_id) în lucru chiar acum
_busy_lock = threading.Lock()


def remember_score(folder: Path, key: str, pct: float) -> None:
    with _scores_lock:  # bucățile se ascultă în paralel
        save_scores(folder, {**load_scores(folder), key: pct})


def combine(meta_pct: float, audio_pct: float | None) -> float:
    if audio_pct is None:
        return meta_pct
    return round(AUDIO_WEIGHT * audio_pct + (1 - AUDIO_WEIGHT) * meta_pct, 1)


def confirmed_by_audio(audio_pct: float | None) -> bool:
    """Sunetul a fost ascultat și seamănă cu piesa."""
    return audio_pct is not None and audio_pct >= AUDIO_MIN_PCT


def other_recording(audio_pct: float | None) -> bool:
    """Sunetul a fost ascultat și nu are nimic din piesă, la nicio înălțime și la niciun tempo: e altă înregistrare."""
    return audio_pct is not None and audio_pct < AUDIO_OTHER_PCT


def final_pct(meta_pct: float, audio_pct: float | None) -> float:
    """Cât de siguri suntem că videoul e o variantă a piesei, după ce (poate) l-am ascultat.

    - neascultat: rămâne estimarea din titlu, durată și descriere;
    - confirmat după sunet: între 90 și 100 %, după cât de bine se potrivește amprenta (niciodată sub estimare);
    - ascultat, dar neconfirmat: scade, 70 % sunet + 30 % metadate.
    """
    if audio_pct is None:
        return meta_pct
    if confirmed_by_audio(audio_pct):
        scaled = CONFIRMED_FLOOR + (100 - CONFIRMED_FLOOR) * (audio_pct - AUDIO_MIN_PCT) / (100 - AUDIO_MIN_PCT)
        return round(max(meta_pct, min(100.0, scaled)), 1)
    return combine(meta_pct, audio_pct)
