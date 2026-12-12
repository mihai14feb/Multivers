"""Alege cele mai bune secunde dintr-o variantă: partea cu cea mai multă energie, pornită pe un beat.

`pick_start` e calculul curat (numpy), ușor de testat. `best_start` citește fișierul cu librosa
și îi dă lui `pick_start` energia, atacurile și beat-urile.
"""

from pathlib import Path

import numpy as np


def _normalize(x: np.ndarray) -> np.ndarray:
    top = float(x.max()) if x.size else 0.0
    return x / top if top > 0 else np.zeros_like(x, dtype=float)


def pick_start(
    energy: np.ndarray,
    onset: np.ndarray,
    hop_sec: float,
    beat_times: np.ndarray,
    window_sec: float = 15.0,
) -> float:
    """Începutul ferestrei de `window_sec` cu cel mai bun scor, în secunde.

    Scorul unei ferestre: 70 % energia medie (refrenul, drop-ul) + 30 % densitatea atacurilor (ritmul).
    Fereastra pornește doar pe un beat, ca hook-ul să intre pe ritm. Fără beat-uri, se încearcă din 0,5 în 0,5 s.
    """
    n = min(len(energy), len(onset))
    duration = n * hop_sec
    if n == 0 or duration <= window_sec:
        return 0.0

    signal = 0.7 * _normalize(np.asarray(energy[:n], dtype=float)) + 0.3 * _normalize(np.asarray(onset[:n], dtype=float))
    total = np.concatenate([[0.0], np.cumsum(signal)])
    win = max(1, int(round(window_sec / hop_sec)))
    last = duration - window_sec

    starts = np.asarray([t for t in beat_times if 0 <= t <= last], dtype=float)
    if starts.size == 0:
        starts = np.arange(0.0, last + 1e-9, 0.5)

    best_t, best_score = 0.0, -1.0
    for t in starts:
        i = int(round(t / hop_sec))
        j = min(n, i + win)
        score = (total[j] - total[i]) / win
        if score > best_score + 1e-9:  # la egalitate rămâne prima fereastră
            best_t, best_score = float(t), score
    return round(best_t, 3)


def beat_times(path: str | Path) -> list[float]:
    """Beat-urile unui fișier audio, în secunde de la începutul lui."""
    import librosa

    y, sr = librosa.load(str(path), sr=22050, mono=True)
    _, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=512)
    return [round(float(t), 3) for t in np.atleast_1d(librosa.frames_to_time(beats, sr=sr, hop_length=512))]


def best_start(path: str | Path, window_sec: float = 15.0) -> float:
    """Citește audio-ul și întoarce de unde încep cele mai bune `window_sec` secunde."""
    import librosa

    y, sr = librosa.load(str(path), sr=22050, mono=True)
    hop = 512
    energy = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    _, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop)
    beat_times = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
    return pick_start(energy, onset, hop / sr, np.atleast_1d(beat_times), window_sec)
