"""Încadrarea pe artist: unde tăiem o filmare lată ca să rămână în cadrul vertical 9:16.

Fără biblioteci noi (pe laptopul de demo se instalează greu): doar ffmpeg și numpy.

Din bucata folosită în clip luăm 2 cadre pe secundă, mici (160 px lățime), și dăm fiecărei coloane un scor:
- piele: pixeli în culorile pielii (regula clasică YCbCr), cu greutate mai mare sus, unde stau fețele;
- mișcare: cât se schimbă coloana de la un cadru la altul (cine cântă sau dansează);
- centru: o preferință ușoară pentru mijloc, ca un zgomot de pe margine să nu mute cadrul.
Alegem fereastra de lățimea cadrului vertical cu cel mai mare scor. Cadrul e fix pe tot clipul (un cadru care se
plimbă arată tremurat). Când nimic nu iese în evidență, rămâne mijlocul.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

SAMPLE_WIDTH = 160
SAMPLE_FPS = 2
SKIN_WEIGHT, MOTION_WEIGHT = 0.6, 0.4
CENTER_SIGMA = 0.45  # cât de tare preferăm mijlocul, ca fracție din lățime (mai mare = mai puțin)
MIN_CONTRAST = 0.12  # sub atât, scorul ferestrei alese nu e destul de diferit de al mijlocului: rămâne mijlocul


def sample_frames(src: str | Path, start_sec: float = 0.0, duration_sec: float | None = None,
                  width: int = SAMPLE_WIDTH, fps: int = SAMPLE_FPS) -> np.ndarray:
    """Cadrele mici (N × H × W × 3, RGB) din bucata [start, start + durată] a filmării."""
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{start_sec:.3f}", "-i", str(src)]
    if duration_sec:
        args += ["-t", f"{duration_sec:.3f}"]
    args += ["-vf", f"fps={fps},scale={width}:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0:s=x", str(src)], capture_output=True, text=True, check=True).stdout.strip()
    raw = subprocess.run(args, capture_output=True, check=True).stdout
    if not raw:
        return np.zeros((0, 1, width, 3), dtype=np.uint8)
    # înălțimea după scalare: o deducem din mărimea unui cadru (ffmpeg ține cont și de rotirea de pe telefon)
    src_w, src_h = (int(v) for v in probe.split("x")[:2])
    for height in _candidate_heights(width, src_w, src_h):
        frame = width * height * 3
        if height > 0 and len(raw) % frame == 0:
            return np.frombuffer(raw, np.uint8).reshape(-1, height, width, 3)
    raise ValueError("Nu pot citi cadrele filmării.")


def _candidate_heights(width: int, src_w: int, src_h: int) -> list[int]:
    out = []
    for w, h in ((src_w, src_h), (src_h, src_w)):  # și rotit
        hh = round(width * h / w)
        out += [hh - hh % 2, hh + hh % 2, hh]
    return [h for h in dict.fromkeys(out) if h > 0]


def skin_mask(frames: np.ndarray) -> np.ndarray:
    """1 unde pixelul are culoarea pielii (YCbCr: Cb 77–127, Cr 133–173), altfel 0."""
    rgb = frames.astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
    y = 0.299 * r + 0.587 * g + 0.114 * b
    return ((cb >= 77) & (cb <= 127) & (cr >= 133) & (cr <= 173) & (y > 40)).astype(np.float32)


def _normalize(x: np.ndarray) -> np.ndarray:
    x = x - x.min()
    top = x.max()
    return x / top if top > 1e-9 else np.zeros_like(x)


def column_scores(frames: np.ndarray) -> np.ndarray:
    """Cât „artist” e în fiecare coloană (0–1, înainte de preferința pentru centru)."""
    n, h, w, _ = frames.shape
    if n == 0:
        return np.zeros(w)
    rows = np.linspace(1.4, 0.6, h, dtype=np.float32)[None, :, None]  # sus contează mai mult (fețele)
    skin = (skin_mask(frames) * rows).mean(axis=(0, 1))
    if n > 1:
        gray = frames.astype(np.float32).mean(axis=3)
        motion = np.abs(np.diff(gray, axis=0)).mean(axis=(0, 1))
    else:
        motion = np.zeros(w)
    return SKIN_WEIGHT * _normalize(skin) + MOTION_WEIGHT * _normalize(motion)


def best_center(scores: np.ndarray, window: int) -> float:
    """Centrul ferestrei (ca fracție din lățime) cu cel mai mare scor; 0,5 când nimic nu iese în evidență."""
    w = len(scores)
    window = max(1, min(window, w))
    if window >= w or not scores.any():
        return 0.5
    x = (np.arange(w) + 0.5) / w
    prior = np.exp(-0.5 * ((x - 0.5) / CENTER_SIGMA) ** 2)
    weighted = scores * prior
    sums = np.convolve(weighted, np.ones(window), mode="valid")  # sums[i] = fereastra care începe la i
    best = int(np.argmax(sums))
    middle = (w - window) // 2
    peak = sums[best]
    if peak <= 0 or (peak - sums[middle]) / peak < MIN_CONTRAST:
        return 0.5
    # orice fereastră care cuprinde artistul are același scor: centrăm cadrul pe „greutatea” lui din fereastră
    center = (best + window / 2) / w
    for _ in range(3):
        lo = int(round(min(max(center * w - window / 2, 0), w - window)))
        part = scores[lo:lo + window]
        if part.sum() <= 0:
            break
        center = float((np.arange(lo, lo + window) + 0.5) @ part / part.sum()) / w
    half = window / 2 / w
    return float(min(max(center, half), 1 - half))


def subject_center(src: str | Path, out_w: int, out_h: int, start_sec: float = 0.0,
                   duration_sec: float | None = None) -> float:
    """Unde e artistul pe orizontală (0 = stânga, 1 = dreapta), pentru un cadru final out_w × out_h."""
    try:
        frames = sample_frames(src, start_sec, duration_sec)
    except (subprocess.CalledProcessError, ValueError):
        return 0.5
    if frames.size == 0:
        return 0.5
    _, h, w, _ = frames.shape
    window = round(h * out_w / out_h)  # lățimea cadrului vertical, la scara cadrelor mici
    return best_center(column_scores(frames), window)
