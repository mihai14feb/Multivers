"""Găsește exact cu cât a fost schimbată o variantă (înălțime și tempo), ca amprenta să o poată recunoaște.

Chromaprint recunoaște o bucată doar dacă e readusă aproape exact la forma originalului: la o greșeală de
0,5 % din viteză scorul scade de la ~90 % la ~40 %, la 1 % ajunge spre 25 %. O grilă de viteze din 5 în 5 %
ratează deci aproape orice nightcore sau slowed real. Aici:

1. `pitch_candidates` compară spectrul mediu al bucății cu al masterului, pe o axă logaritmică de frecvențe.
   O schimbare de înălțime e o deplasare pe această axă, deci vârful corelației dă raportul de înălțime,
   cu o precizie de ~0,2 %.
2. `best_match` verifică apoi cu Chromaprint: întâi „reeșantionare” (tempo = înălțime, cazul obișnuit),
   apoi tempo separat de înălțime (cine vrea să scape de Content ID le schimbă diferit), în jurul vitezei
   estimate din durata videoului.

Măsurat pe 27 de bucăți reale („Rampampam”, Minelli): vezi README.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .match import (
    SAMPLE_RATE,
    Fingerprint,
    FingerprintError,
    ffmpeg_path,
    fingerprint,
    fingerprints,
    similarity_pct,
)

BINS_PER_OCTAVE = 240  # 5 cenți
FMIN, FMAX = 110.0, 5000.0
NFFT, HOP = 8192, 2048
CHUNK = 128
RATIO_MIN, RATIO_MAX = 0.55, 1.65
ATEMPO_MIN, ATEMPO_MAX = 0.5, 2.0

FINE_STEP = 0.002  # pasul căutării fine: 0,2 %
FINE_STEPS = 3
TEMPO_STEP = 1.015  # pasul grilei de tempo: 1,5 %
TEMPO_STEPS = 6
WIDE_STEP = 1.02  # pasul grilei largi de tempo: 2 %
GOOD_PCT = 70.0  # peste atât nu mai căutăm tempo separat
WEAK_PCT = 35.0  # sub atât căutăm și mai departe: alte înălțimi posibile și orice tempo

Pair = tuple[float, float]  # (înălțime, tempo), ca rapoarte față de master


@dataclass(frozen=True)
class Reference:
    """Ce știm despre master: amprenta Chromaprint și spectrul mediu (pentru estimarea înălțimii)."""

    fingerprint: Fingerprint
    spectrum: np.ndarray | None = None


@dataclass(frozen=True)
class Match:
    pct: float
    pitch: float
    tempo: float


def decode(path: Path | str, start_sec: float = 0, length_sec: float | None = None) -> np.ndarray:
    cmd = [ffmpeg_path(), "-v", "error", "-nostdin"]
    if start_sec:
        cmd += ["-ss", str(start_sec)]
    if length_sec:
        cmd += ["-t", str(length_sec)]
    cmd += ["-i", str(path), "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"]
    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0:
        raise FingerprintError(f"Nu pot citi sunetul din {Path(path).name}: {proc.stderr.decode(errors='replace').strip()}")
    return np.frombuffer(proc.stdout, dtype="<i2").astype(np.float32) / 32768


def spectrum_of(samples: np.ndarray) -> np.ndarray | None:
    """Spectrul mediu pe axă logaritmică (5 cenți pe pas), fără anvelopă: rămân doar vârfurile notelor."""
    frames = 1 + (len(samples) - NFFT) // HOP if len(samples) >= NFFT else 0
    if frames < 4:
        return None
    window = np.hanning(NFFT).astype(np.float32)
    total = np.zeros(NFFT // 2 + 1)
    floor = 0.0
    for first in range(0, frames, CHUNK):  # pe bucăți, ca o piesă lungă să nu ceară sute de MB
        idx = np.arange(NFFT)[None, :] + HOP * np.arange(first, min(first + CHUNK, frames))[:, None]
        mag = np.abs(np.fft.rfft(samples[idx] * window, axis=1))
        floor = floor or 0.01 * float(mag.mean()) + 1e-9
        total += np.log(mag + floor).sum(axis=0)
    mean = np.exp(total / frames)
    freqs = np.fft.rfftfreq(NFFT, 1 / SAMPLE_RATE)
    bins = int(np.log2(FMAX / FMIN) * BINS_PER_OCTAVE)
    log_freqs = FMIN * 2 ** (np.arange(bins) / BINS_PER_OCTAVE)
    values = np.log(np.interp(log_freqs, freqs, mean) + 1e-12)
    half = BINS_PER_OCTAVE // 2
    envelope = np.convolve(values, np.ones(half) / half, mode="same")
    return values - envelope


def spectrum(path: Path | str, start_sec: float = 0, length_sec: float | None = None) -> np.ndarray | None:
    return spectrum_of(decode(path, start_sec, length_sec))


def pitch_candidates(master: np.ndarray, clip: np.ndarray, count: int = 3) -> list[tuple[float, float]]:
    """Rapoartele de înălțime cele mai probabile (bucată / master), cu tăria corelației, cel mai bun primul."""
    lo = int(np.floor(np.log2(RATIO_MIN) * BINS_PER_OCTAVE))
    hi = int(np.ceil(np.log2(RATIO_MAX) * BINS_PER_OCTAVE))
    shifts = np.arange(lo, hi + 1)
    corr = np.zeros(len(shifts))
    for n, s in enumerate(shifts):
        a, b = (master[: len(master) - s], clip[s:]) if s >= 0 else (master[-s:], clip[: len(clip) + s])
        size = min(len(a), len(b))
        if size < BINS_PER_OCTAVE:
            continue
        a, b = a[:size] - a[:size].mean(), b[:size] - b[:size].mean()
        corr[n] = float(a @ b) / (float(np.linalg.norm(a) * np.linalg.norm(b)) + 1e-12)
    peaks = [i for i in range(1, len(corr) - 1) if corr[i] >= corr[i - 1] and corr[i] > corr[i + 1] and corr[i] > 0]
    peaks.sort(key=lambda i: -corr[i])
    out = []
    for i in peaks[:count]:
        curve = corr[i - 1] - 2 * corr[i] + corr[i + 1]
        delta = 0.5 * (corr[i - 1] - corr[i + 1]) / curve if curve else 0.0
        out.append((float(2 ** ((shifts[i] + delta) / BINS_PER_OCTAVE)), float(corr[i])))
    return out


def usable(pair: Pair) -> bool:
    pitch, tempo = pair
    return RATIO_MIN <= pitch <= RATIO_MAX and (pitch == tempo or ATEMPO_MIN <= pitch / tempo <= ATEMPO_MAX)


def resample_pairs(pitch: float) -> list[Pair]:
    rates = [round(pitch * (1 + k * FINE_STEP), 5) for k in range(-FINE_STEPS, FINE_STEPS + 1)]
    return [(r, r) for r in rates]


def tempo_pairs(pitch: float, hint: float | None) -> list[Pair]:
    """Tempo separat de înălțime: o grilă în jurul vitezei din durata videoului și una, mai mică, în jurul înălțimii."""
    tempos = [(hint or pitch) * TEMPO_STEP**j for j in range(-TEMPO_STEPS, TEMPO_STEPS + 1)]
    tempos += [pitch * TEMPO_STEP**j for j in (-3, -2, -1, 1, 2, 3)]
    kept: list[float] = []
    for t in sorted(tempos, key=lambda t: abs(t - (hint or pitch))):
        covered_by_resample = abs(t / pitch - 1) <= FINE_STEP * FINE_STEPS
        if not covered_by_resample and all(abs(t / k - 1) > 0.004 for k in kept):
            kept.append(t)
    return [(pitch, round(t, 5)) for t in kept]


def wide_tempo_pairs(pitch: float) -> list[Pair]:
    """Orice tempo, din 2 în 2 %: pentru videouri tăiate sau lungite, la care durata nu spune nimic despre viteză."""
    out, tempo = [], RATIO_MIN
    while tempo <= RATIO_MAX:
        out.append((pitch, round(tempo, 5)))
        tempo *= WIDE_STEP
    return out


def polish_pairs(best: Pair) -> list[Pair]:
    pitch, tempo = best
    out = [(pitch, round(tempo * (1 + d), 5)) for d in (-0.01, -0.005, 0.005, 0.01)]
    out += [(round(pitch * (1 + d), 5), tempo) for d in (-0.004, -0.002, 0.002, 0.004)]
    return out


def best_match(
    reference: Reference, path: Path | str, speed_hint: float | None = None, start_sec: float = 0, length_sec: float = 30
) -> Match:
    """Cel mai bun scor Chromaprint al bucății față de master, cu înălțimea și tempo-ul la care s-a potrivit."""
    if reference.spectrum is None:
        raise FingerprintError("Lipsește spectrul masterului.")
    clip = spectrum(path, start_sec, length_sec)
    candidates = pitch_candidates(reference.spectrum, clip) if clip is not None else []
    if not candidates:  # bucată prea scurtă sau mută: încercăm măcar viteza din durată
        candidates = [(speed_hint or 1.0, 0.0)]
    pitch = candidates[0][0]
    tried: list[Pair] = []
    best: Match | None = None

    def search(pairs: list[Pair], spacing: float = 0.003) -> None:
        nonlocal best
        fresh: list[Pair] = []
        for pair in pairs:  # o pereche prea aproape de una încercată nu aduce nimic nou
            near = any(abs(pair[0] / q[0] - 1) < spacing and abs(pair[1] / q[1] - 1) < spacing for q in tried + fresh)
            if usable(pair) and not near:
                fresh.append(pair)
        tried.extend(fresh)
        if not fresh:
            return
        for pair, fragment in zip(fresh, fingerprints(path, start_sec, length_sec, fresh)):
            pct = similarity_pct(reference.fingerprint, fragment)
            if best is None or pct > best.pct:
                best = Match(pct, pair[0], pair[1])

    def polish() -> None:
        if best is not None and best.pitch != best.tempo:
            search(polish_pairs((best.pitch, best.tempo)), spacing=0.001)

    search(resample_pairs(pitch), spacing=0.001)  # 1. reeșantionare: tempo = înălțime
    if best is None or best.pct < GOOD_PCT:  # 2. tempo separat, în jurul vitezei din durată
        search(tempo_pairs(pitch, speed_hint))
        polish()
    if best is None or best.pct < WEAK_PCT:  # 3. tot nimic: alte înălțimi posibile, apoi orice tempo
        for other, _ in candidates[1:]:
            search(resample_pairs(other), spacing=0.001)
        if len(candidates) > 1:
            search(tempo_pairs(candidates[1][0], speed_hint))
        search(wide_tempo_pairs(pitch), spacing=0.008)
        polish()
    return best or Match(0.0, pitch, pitch)


def reference_file(path: Path | str) -> Reference:
    return Reference(fingerprint(path, 0, None), spectrum(path))


def reference_key(key: str, store=None, bucket=None) -> Reference:
    import tempfile

    from multivers_contracts.storage import bucket_name, get_bytes, make_client

    data = get_bytes(store or make_client(), bucket or bucket_name(), key)
    # Fișier închis într-un folder temporar: pe Windows, ffmpeg nu poate deschide un NamedTemporaryFile încă deschis.
    with tempfile.TemporaryDirectory(prefix="mv-amprenta-") as tmp:
        path = Path(tmp) / f"master{Path(key).suffix}"
        path.write_bytes(data)
        return reference_file(path)
