"""O piesă sintetică, pentru teste și pentru măsurarea vitezei: acorduri, bas, tobă pe fiecare bătaie și o „voce”.

Nu sună a muzică adevărată, dar are tempo și tonalitate cunoscute, deci analiza și variantele se pot verifica exact.
"""

import numpy as np

from . import SR

LA_MINOR = ((57, 60, 64), (50, 53, 57), (52, 55, 59), (57, 60, 64))  # Am Dm Em Am
DO_MAJOR = ((60, 64, 67), (65, 69, 72), (67, 71, 74), (60, 64, 67))  # C F G C
FA_MINOR = ((53, 56, 60), (58, 61, 65), (60, 63, 67), (53, 56, 60))  # Fm B♭m Cm Fm


def midi_hz(note: float) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


def song(bpm: float = 128.0, seconds: float = 20.0, chords=LA_MINOR, voice: bool = True, seed: int = 0) -> np.ndarray:
    """Stereo float32 (2, n) la 44,1 kHz. Acordurile sunt larg în stereo, toba, basul și vocea sunt pe centru."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    beat = 60.0 / bpm
    rng = np.random.default_rng(seed)
    left, right, center = np.zeros(n), np.zeros(n), np.zeros(n)
    for i, start in enumerate(np.arange(0.0, seconds, beat * 4)):
        chord = chords[i % len(chords)]
        s, e = int(start * SR), min(n, int((start + beat * 4) * SR))
        for j, note in enumerate(chord):
            f = midi_hz(note)
            tone = 0.08 * (np.sin(2 * np.pi * f * t[s:e]) + 0.4 * np.sin(4 * np.pi * f * t[s:e]) + 0.2 * np.sin(6 * np.pi * f * t[s:e]))
            pan = (0.2, 0.5, 0.8)[j % 3]
            left[s:e] += tone * (1 - pan) * 1.6
            right[s:e] += tone * pan * 1.6
        center[s:e] += 0.12 * np.sin(2 * np.pi * midi_hz(chord[0] - 24) * t[s:e])
        if voice:  # o notă ținută, cu vibrato, pe terța acordului, o octavă mai sus
            f = midi_hz(chord[1] + 12) * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * t[s:e]))
            center[s:e] += 0.1 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(e - s)
    for b in np.arange(0.0, seconds, beat):
        s = int(b * SR)
        k = min(3000, n - s)
        env = np.exp(-np.arange(k) / 500)
        center[s:s + k] += 0.5 * np.sin(2 * np.pi * (50 + 90 * np.exp(-np.arange(k) / 300)) * np.arange(k) / SR) * env
        center[s:s + k] += 0.1 * rng.normal(0, 1, k) * env
    return np.stack([left + center, right + center]).astype(np.float32)
