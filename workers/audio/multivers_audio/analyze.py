"""Analiza unei piese: tempo, tonalitate și durată.

Tempo-ul vine din pozițiile bătăilor (panta lor, nu o singură estimare), deci iese exact și
pentru valori ca 128 sau 87,5 BPM. Tonalitatea vine din profilul notelor (Krumhansl–Kessler)
și e scrisă ca în contract și în `apps/api/app/services/music.py`: „La minor”, „Mi♭ major”.
"""

from dataclasses import dataclass

import librosa
import numpy as np

from . import SR
from .audio_io import duration_sec

ANALYSIS_SR = 22050
HOP = 512
MAX_SECONDS = 240  # destul pentru tempo și tonalitate; ține analiza la câteva secunde

MAJOR_NAMES = ["Do", "Re♭", "Re", "Mi♭", "Mi", "Fa", "Fa#", "Sol", "La♭", "La", "Si♭", "Si"]
MINOR_NAMES = ["Do", "Do#", "Re", "Mi♭", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "Si♭", "Si"]
PITCH_CLASS = {"Do": 0, "Do#": 1, "Re♭": 1, "Re": 2, "Re#": 3, "Mi♭": 3, "Mi": 4, "Fa": 5, "Fa#": 6, "Sol♭": 6,
               "Sol": 7, "Sol#": 8, "La♭": 8, "La": 9, "La#": 10, "Si♭": 10, "Si": 11}

# cât de des apare fiecare treaptă într-o tonalitate majoră și într-una minoră (Krumhansl–Kessler)
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


@dataclass(frozen=True)
class Analysis:
    bpm: float | None
    key: str | None
    duration_sec: float


def _mono(audio: np.ndarray, max_seconds: float = MAX_SECONDS) -> np.ndarray:
    mono = audio[:, : int(max_seconds * SR)].mean(axis=0)
    return librosa.resample(mono, orig_sr=SR, target_sr=ANALYSIS_SR)


def beat_times(audio: np.ndarray, max_seconds: float = MAX_SECONDS) -> np.ndarray:
    """Momentele bătăilor, în secunde. Gol dacă piesa nu are un ritm clar."""
    y = _mono(audio, max_seconds)
    if y.size < ANALYSIS_SR or float(np.abs(y).max()) < 1e-4:
        return np.array([])
    _, frames = librosa.beat.beat_track(y=y, sr=ANALYSIS_SR, hop_length=HOP)
    return librosa.frames_to_time(np.asarray(frames), sr=ANALYSIS_SR, hop_length=HOP)


def fold_bpm(bpm: float, low: float = 70.0, high: float = 170.0) -> float:
    """Aduce tempo-ul în intervalul obișnuit: 60 și 240 BPM înseamnă aceeași piesă ca 120."""
    while bpm < low:
        bpm *= 2
    while bpm >= high:
        bpm /= 2
    return bpm


def tempo_from_beats(beats: np.ndarray) -> float | None:
    """Tempo-ul din panta bătăilor: media pe toată piesa, deci mult mai precisă decât un singur interval."""
    if beats.size < 8:
        return None
    period = float(np.polyfit(np.arange(beats.size), beats, 1)[0])
    if period <= 0:
        return None
    bpm = fold_bpm(60.0 / period)
    nearest = round(bpm)
    return float(nearest) if abs(bpm - nearest) < 0.25 else round(bpm, 1)  # muzica produsă e aproape mereu pe BPM întreg


def tempo(audio: np.ndarray) -> float | None:
    return tempo_from_beats(beat_times(audio))


def key_name(pitch_class: int, minor: bool) -> str:
    return f"{(MINOR_NAMES if minor else MAJOR_NAMES)[pitch_class % 12]} {'minor' if minor else 'major'}"


def parse_key(name: str | None) -> tuple[int, bool] | None:
    """„La♭ major” → (8, False). None dacă numele nu e o tonalitate cunoscută."""
    parts = (name or "").split()
    if len(parts) != 2 or parts[0] not in PITCH_CLASS or parts[1] not in ("major", "minor"):
        return None
    return PITCH_CLASS[parts[0]], parts[1] == "minor"


def key_from_chroma(chroma: np.ndarray) -> str | None:
    """Cele 12 energii ale notelor (Do, Do#, … Si) → tonalitatea care li se potrivește cel mai bine."""
    chroma = np.asarray(chroma, dtype=float)
    if chroma.shape != (12,) or not np.isfinite(chroma).all() or chroma.std() < 1e-9:
        return None
    best, best_score = None, -2.0
    for tonic in range(12):
        for minor, profile in ((False, MAJOR_PROFILE), (True, MINOR_PROFILE)):
            score = float(np.corrcoef(chroma, np.roll(profile, tonic))[0, 1])
            if score > best_score:
                best, best_score = (tonic, minor), score
    return key_name(*best) if best else None


def key(audio: np.ndarray) -> str | None:
    y = _mono(audio)
    if y.size < ANALYSIS_SR or float(np.abs(y).max()) < 1e-4:
        return None
    harmonic = librosa.effects.harmonic(y, margin=2.0)  # fără tobe: ele acoperă toate notele
    chroma = librosa.feature.chroma_cqt(y=harmonic, sr=ANALYSIS_SR, hop_length=HOP)
    return key_from_chroma(chroma.mean(axis=1))


def analyze(audio: np.ndarray) -> Analysis:
    return Analysis(bpm=tempo(audio), key=key(audio), duration_sec=round(duration_sec(audio), 2))
