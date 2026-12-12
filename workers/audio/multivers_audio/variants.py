"""Variantele unei piese: sped up, slowed + reverb, bass boost, acapella, karaoke.

Fiecare variantă pleacă de la o sursă (masterul sau o pistă separată), trece prin efectele
din `VariantParams` și se termină cu masteringul. Efectele sunt funcții mici, de sine stătătoare.
"""

import numpy as np
import pedalboard

from . import SR, AudioError
from .master import master

# din ce se face fiecare variantă
SOURCE = {"acapella": "vocals", "karaoke": "instrumental"}
BASS_CUTOFF_HZ = 120.0
REVERB_TAIL_SEC = 3.0


def source_for(variant_type: str) -> str:
    """„master”, „vocals” sau „instrumental”."""
    return SOURCE.get(variant_type, "master")


def stretch(audio: np.ndarray, tempo_pct: float = 0.0, pitch_st: float = 0.0) -> np.ndarray:
    """Schimbă tempo-ul și înălțimea independent (Rubber Band): +20 % tempo nu subțiază vocea."""
    if abs(tempo_pct) < 1e-6 and abs(pitch_st) < 1e-6:
        return audio
    factor = 1.0 + tempo_pct / 100.0
    if factor <= 0.1:
        raise AudioError("Tempo-ul cerut e prea mic. Alege o valoare între −30 % și +30 %.")
    return pedalboard.time_stretch(audio, SR, stretch_factor=factor, pitch_shift_in_semitones=float(pitch_st))


def bass_boost(audio: np.ndarray, gain_db: float) -> np.ndarray:
    """Ridică frecvențele de sub 120 Hz cu `gain_db`. Restul spectrului rămâne neatins."""
    if gain_db <= 0:
        return audio
    return pedalboard.LowShelfFilter(cutoff_frequency_hz=BASS_CUTOFF_HZ, gain_db=float(gain_db))(audio, SR)


def reverb(audio: np.ndarray, mix_pct: float) -> np.ndarray:
    """Adaugă reverb: `mix_pct` e partea de sunet reverberat. Piesa se lungește cu coada reverbului."""
    if mix_pct <= 0:
        return audio
    mix = min(float(mix_pct), 100.0) / 100.0
    padded = np.concatenate([audio, np.zeros((audio.shape[0], int(REVERB_TAIL_SEC * SR)), dtype=np.float32)], axis=1)
    # scările JUCE: dry_level 0,5 și wet_level 1/3 înseamnă fiecare volum neschimbat
    effect = pedalboard.Reverb(room_size=0.78, damping=0.45, width=1.0, dry_level=0.5 * (1.0 - mix), wet_level=mix / 3.0)
    return trim_tail(effect(padded, SR), keep=audio.shape[-1])


def trim_tail(audio: np.ndarray, keep: int, floor_db: float = -60.0) -> np.ndarray:
    """Taie liniștea de la final, dar nu mai jos de `keep` eșantioane."""
    loud = np.flatnonzero(np.abs(audio).max(axis=0) > 10 ** (floor_db / 20))
    end = max(keep, int(loud[-1]) + 1 if loud.size else 0)
    return audio[:, :end]


def apply_params(audio: np.ndarray, tempo_pct: float = 0.0, pitch_st: float = 0.0, bass_db: float = 0.0,
                 reverb_mix_pct: float = 0.0) -> np.ndarray:
    """Efectele, în ordinea în care se aud bine: întâi tempo și înălțime, apoi bas, la final reverb."""
    out = stretch(audio, tempo_pct, pitch_st)
    out = bass_boost(out, bass_db)
    return reverb(out, reverb_mix_pct)


def render(source: np.ndarray, tempo_pct: float = 0.0, pitch_st: float = 0.0, bass_db: float = 0.0,
           reverb_mix_pct: float = 0.0) -> tuple[np.ndarray, float]:
    """Sursa → varianta masterizată și volumul ei (LUFS)."""
    return master(apply_params(source, tempo_pct, pitch_st, bass_db, reverb_mix_pct))
