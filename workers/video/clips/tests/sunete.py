"""Sunete de probă făcute din numere (fără fișiere în repo): ceva care sună a vorbire și ceva care sună a muzică."""

import numpy as np

SR = 16000


def speechlike(seconds: float, seed: int = 0) -> np.ndarray:
    """Silabe scurte, cu voce și fără, despărțite de goluri mici; o pauză de respirație la câteva secunde."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * SR), np.float32)
    t, since_pause = 0.15, 0.0
    while t < seconds - 0.4:
        length = rng.uniform(0.12, 0.25)
        n = int(length * SR)
        tt = np.arange(n) / SR
        if rng.random() < 0.65:   # vocală: ton cu armonice
            pitch = rng.uniform(110, 190)
            wave = sum(np.sin(2 * np.pi * pitch * k * tt) / k for k in range(1, 9))
        else:                      # consoană: zgomot
            wave = rng.standard_normal(n) * 0.6
        envelope = np.sin(np.pi * np.arange(n) / n) ** 0.7
        a = int(t * SR)
        out[a:a + n] += (wave * envelope * rng.uniform(0.5, 1.0))[: len(out) - a]
        gap = rng.uniform(0.04, 0.11)
        since_pause += length + gap
        if since_pause > rng.uniform(2.0, 3.2):
            gap, since_pause = rng.uniform(0.45, 0.7), 0.0
        t += length + gap
    return (0.7 * out / max(1e-9, np.abs(out).max())).astype(np.float32)


def music(seconds: float, level: float = 1.0, drums: bool = True, seed: int = 0, bpm: float = 120.0) -> np.ndarray:
    """Acorduri ținute, bas și, dacă se cere, tobe pe fiecare beat."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * SR)) / SR
    y = np.zeros_like(t)
    beat = 60 / bpm
    chords = [[220, 277.2, 329.6], [196, 246.9, 293.7], [174.6, 220, 261.6], [196, 246.9, 293.7]]
    for i in range(int(seconds / (2 * beat)) + 1):
        a, b = int(i * 2 * beat * SR), min(len(t), int((i + 1) * 2 * beat * SR))
        if a >= len(t):
            break
        tt = t[a:b] - t[a]
        for f in chords[i % 4]:
            y[a:b] += 0.12 * np.sign(np.sin(2 * np.pi * f * tt)) * np.exp(-tt * 0.8) + 0.1 * np.sin(np.pi * f * tt)
    if drums:
        for k in range(int(seconds / beat) + 1):
            a = int(k * beat * SR)
            n = min(len(t) - a, int(0.18 * SR))
            if n <= 0:
                break
            tt = np.arange(n) / SR
            y[a:a + n] += 0.6 * np.sin(2 * np.pi * (120 * np.exp(-tt * 25) + 45) * tt) * np.exp(-tt * 18)
            a2 = a + int(beat / 2 * SR)
            n2 = min(len(t) - a2, int(0.05 * SR))
            if n2 > 0:
                y[a2:a2 + n2] += 0.15 * rng.standard_normal(n2) * np.exp(-np.arange(n2) / SR * 80)
    return (level * 0.8 * y / np.abs(y).max()).astype(np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * SR), np.float32)


def editorial_72() -> np.ndarray:
    """Proba de 72 s: vorbire 0–20, piesă 20–56 (partea tare până la 38, apoi mai încet), vorbire 56–72."""
    parts = [speechlike(19.6, 1), silence(0.4), music(18.0, 1.0), music(17.6, 0.3, drums=False, seed=1),
             silence(0.4), speechlike(16.0, 2)]
    return np.concatenate(parts)
