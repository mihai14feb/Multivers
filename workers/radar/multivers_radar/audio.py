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
from .speed import Reference, best_match, reference_file, reference_key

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
SECOND_DIR = "a-doua"
REFERENCES_DIR = Path("data/radar/referinte")


class Heard(float):
    pitch: float | None = None
    tempo: float | None = None
    ref: str | None = None

    @classmethod
    def of(cls, pct: float, proof: dict | None = None) -> Heard:
        out = cls(pct)
        for k, v in (proof or {}).items():
            if k in ("pitch", "tempo", "ref"):
                setattr(out, k, v)
        return out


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


def second_start(duration_sec: float | None) -> float | None:
    first = clip_start(duration_sec)
    if duration_sec is None:
        return first + CLIP_SEC + 60
    start = round(min(max(first + CLIP_SEC + 15, duration_sec * 0.55), duration_sec - CLIP_SEC), 1)
    return start if start >= first + CLIP_SEC / 2 else None


def doubtful(pct: float) -> bool:
    return AUDIO_OTHER_PCT <= pct < AUDIO_MIN_PCT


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


Refs = Reference | Fingerprint | Sequence[tuple[str, Reference]]


def as_reference(reference: Reference | Fingerprint) -> Reference:
    return reference if isinstance(reference, Reference) else Reference(reference)


def as_references(reference: Refs) -> list[tuple[str, Reference]]:
    if isinstance(reference, Reference) or not reference or not isinstance(reference[0], tuple):
        return [("master", as_reference(reference))]
    return list(reference)


def score_tag(reference: Refs) -> str:
    prints = ";".join(",".join(map(str, r.fingerprint)) for _, r in as_references(reference))
    return f"{SCORE_VERSION}:{hashlib.sha1(prints.encode()).hexdigest()[:12]}"


def references_dir(track_id: str) -> Path:
    base = REFERENCES_DIR if REFERENCES_DIR.is_absolute() else repo_root() / REFERENCES_DIR
    return base / track_id


def references(master_key: str, track_id: str | None = None) -> list[tuple[str, Reference]]:
    out = [("master", reference_key(master_key))]
    if track_id and (folder := references_dir(track_id)).is_dir():
        for path in sorted(p for p in folder.iterdir() if p.suffix.lower() in EXTS + (".flac",)):
            try:
                out.append((path.stem, reference_file(path)))
            except FingerprintError:
                pass
    return out


def score_piece(refs: list[tuple[str, Reference]], path: Path, speed: float | None) -> Heard:
    best = Heard(0.0)
    for name, reference in refs:
        if reference.spectrum is None:
            pct, rate = match_pct(reference.fingerprint, path, 0, CLIP_SEC, rates_near(speed))
            heard = Heard.of(pct, {"pitch": rate, "tempo": rate, "ref": name})
        else:
            m = best_match(reference, path, speed, 0, CLIP_SEC)
            heard = Heard.of(m.pct, {"pitch": round(m.pitch, 4), "tempo": round(m.tempo, 4), "ref": name})
        if heard > best or best.ref is None:
            best = heard
        if best >= AUDIO_MIN_PCT:
            break  # confirmat: celelalte referințe nu mai au ce schimba, iar o comparație durează câteva secunde
    return best


def confirm_one(target: Target, reference: Refs, folder: Path, deadline: float, fetch: Download) -> Heard | None:
    refs = as_references(reference)
    path = cached_clip(folder, target.youtube_id) or fetch(
        target.youtube_id, clip_start(target.duration_sec), folder, deadline - time.monotonic()
    )
    if path is None or time.monotonic() > deadline:
        return None
    try:
        heard = score_piece(refs, path, target.speed)
    except FingerprintError:
        path.unlink(missing_ok=True)
        return None
    piece = 1
    if doubtful(heard) and (start := second_start(target.duration_sec)) is not None:
        other = folder / SECOND_DIR
        second = cached_clip(other, target.youtube_id) or fetch(target.youtube_id, start, other, deadline - time.monotonic())
        if second is not None:
            try:
                again = score_piece(refs, second, target.speed)
                if again > heard:
                    heard, piece = again, 2
            except FingerprintError:
                second.unlink(missing_ok=True)
    key = f"{target.youtube_id}:{score_tag(refs)}"
    remember_score(folder, key, float(heard), {"pitch": heard.pitch, "tempo": heard.tempo, "ref": heard.ref, "bucata": piece})
    return heard


def confirm(
    targets: Sequence[Target],
    master_key: str,
    budget_sec: float = BUDGET_SEC,
    fetch: Download = download,
    reference: Refs | None = None,
    folder: Path | None = None,
    grace_sec: float = GRACE_SEC,
    track_id: str | None = None,
) -> dict[str, float]:
    if not targets or not chromaprint_available() or (fetch is download and ytdlp_cmd() is None):
        return {}
    deadline = time.monotonic() + budget_sec
    try:
        reference = as_references(reference) if reference is not None else references(master_key, track_id)
    except Exception:
        return {}
    folder = folder or audio_dir()
    # Un scor calculat o dată nu se mai calculează: pe Windows, amprentele unei bucăți durează câteva secunde.
    tag = score_tag(reference)
    known = load_scores(folder)
    out = {t.youtube_id: Heard.of(known[k], known.get(f"{k}:dovada")) for t in targets if (k := f"{t.youtube_id}:{tag}") in known}
    with _busy_lock:  # ce a rămas în lucru de la scanarea dinainte nu se pornește a doua oară
        todo = [t for t in targets if t.youtube_id not in out and (str(folder), t.youtube_id) not in _busy]
        # Din rest: ce e deja descărcat se ascultă mereu; se descarcă cel mult MAX_VIDEOS noi.
        # Așa fiecare scanare mai ascultă zece videouri noi, până le aude pe toate.
        ready = [t for t in todo if cached_clip(folder, t.youtube_id)]
        fresh = [t for t in todo if not cached_clip(folder, t.youtube_id)][:MAX_VIDEOS]
        _busy.update((str(folder), t.youtube_id) for t in ready + fresh)

    def work(target: Target) -> Heard | None:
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


class ScoresUnreadable(OSError):
    """scoruri.json există, dar nu se poate citi acum (scris în același timp de alt proces)."""


def load_scores(folder: Path, strict: bool = False) -> dict[str, float]:
    """Scorurile ținute minte. Lipsa fișierului înseamnă „nimic ascultat”; un fișier care nu se poate citi nu.

    Pe Windows, citirea în timp ce alt proces înlocuiește fișierul dă PermissionError: se reîncearcă. Dacă tot nu
    merge, `strict` ridică ScoresUnreadable (cine scrie nu are voie să pornească de la gol și să șteargă tot).
    """
    path = folder / SCORES_FILE
    for attempt in range(40):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            time.sleep(0.05 * (attempt + 1) if attempt < 10 else 0.5)
    if strict:
        raise ScoresUnreadable(f"{path} nu se poate citi acum")
    return {}


def save_scores(folder: Path, scores: dict[str, float]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    # nume unic: scanarea, ascultătorul și recuperarea scriu din procese diferite
    tmp = folder / f"{SCORES_FILE}.{os.getpid()}.{threading.get_ident()}.tmp"
    tmp.write_text(json.dumps(scores), encoding="utf-8")
    for attempt in range(40):
        try:
            tmp.replace(folder / SCORES_FILE)
            return
        except PermissionError:  # Windows: fișierul e deschis chiar acum de un cititor
            time.sleep(0.05 * (attempt + 1) if attempt < 10 else 0.5)
    tmp.unlink(missing_ok=True)
    raise ScoresUnreadable(f"{folder / SCORES_FILE} nu se poate înlocui acum")


LOCK_STALE_SEC = 30.0


class scores_lock:
    """Blocare între procese pentru citește-modifică-scrie pe scoruri.json (fișier .lock creat exclusiv)."""

    def __init__(self, folder: Path, wait_sec: float = 30.0):
        self.path, self.wait_sec, self.owned = folder / f"{SCORES_FILE}.lock", wait_sec, False

    def __enter__(self) -> "scores_lock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.wait_sec
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                self.owned = True
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > LOCK_STALE_SEC:  # rămas de la un proces oprit
                        self.path.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
            except OSError:
                pass
            if time.monotonic() > deadline:
                raise ScoresUnreadable(f"{self.path} e ținut de alt proces de peste {self.wait_sec:g} s")
            time.sleep(0.05)

    def __exit__(self, *exc) -> None:
        if self.owned:
            try:
                self.path.unlink()
            except OSError:
                pass


_scores_lock = threading.Lock()
_busy: set[tuple[str, str]] = set()  # (folder, youtube_id) în lucru chiar acum
_busy_lock = threading.Lock()


def remember_score(folder: Path, key: str, pct: float, proof: dict | None = None) -> None:
    """Adaugă un scor fără să piardă ce au scris alții. Dacă fișierul nu se poate citi, scorul nu se scrie."""
    try:
        with _scores_lock, scores_lock(folder):  # bucățile se ascultă în paralel, în mai multe procese
            current = load_scores(folder, strict=True)
            save_scores(folder, {**current, key: pct, **({f"{key}:dovada": proof} if proof else {})})
    except ScoresUnreadable as e:
        print(f"Scorul {key} nu a fost ținut minte: {e}", file=sys.stderr, flush=True)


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
