"""Mastering: volumul la −14 LUFS (ținta platformelor de streaming) și vârful adevărat sub −1 dBTP."""

import numpy as np
import pedalboard
import pyloudnorm
from scipy.signal import resample_poly

from . import SR

TARGET_LUFS = -14.0
CEILING_DB = -1.0
SILENCE_LUFS = -70.0
MAX_BOOST_DB = 24.0  # peste atât am ridica doar zgomotul de fond


def lufs(audio: np.ndarray) -> float:
    """Volumul integrat (ITU-R BS.1770). −70 pentru liniște sau pentru un fragment sub 0,4 secunde."""
    if audio.shape[-1] < int(0.4 * SR) + 1:
        return SILENCE_LUFS
    with np.errstate(divide="ignore"):
        value = float(pyloudnorm.Meter(SR).integrated_loudness(audio.T.astype(np.float64)))
    return max(SILENCE_LUFS, value) if np.isfinite(value) else SILENCE_LUFS


def true_peak_db(audio: np.ndarray) -> float:
    """Vârful dintre eșantioane (măsurat la de 4 ori frecvența), în dBTP."""
    peak = float(np.abs(resample_poly(audio, 4, 1, axis=-1)).max()) if audio.size else 0.0
    return 20 * np.log10(peak) if peak > 0 else -120.0


def gain(audio: np.ndarray, db: float) -> np.ndarray:
    return (audio * 10 ** (db / 20)).astype(np.float32)


def master(audio: np.ndarray, target_lufs: float = TARGET_LUFS, ceiling_db: float = CEILING_DB) -> tuple[np.ndarray, float]:
    """Întoarce audio-ul masterizat și volumul lui măsurat. Liniștea rămâne liniște."""
    current = lufs(audio)
    if current <= SILENCE_LUFS:
        return audio.astype(np.float32), SILENCE_LUFS
    limiter = pedalboard.BrickwallLimiter(ceiling_db=ceiling_db, true_peak=True)
    boost = min(target_lufs - current, MAX_BOOST_DB)
    out = audio
    for _ in range(4):  # limitatorul taie din volum; mai urcăm puțin până ajungem la țintă
        out = limiter(gain(audio, boost), SR)
        missing = target_lufs - lufs(out)
        if abs(missing) <= 0.15 or boost + missing > MAX_BOOST_DB:
            break
        boost += missing
    over = true_peak_db(out) - ceiling_db
    if over > 0.05:  # plasă de siguranță: nu lăsăm niciodată vârful peste plafon
        out = gain(out, -over)
    return out.astype(np.float32), round(lufs(out), 1)
