"""Mashup din două piese: vocea uneia peste instrumentalul celeilalte, sau refrenele lor pe rând.

Piesa B e adusă la tempo-ul și tonalitatea piesei A, apoi bătăile ei sunt puse peste ale lui A.
Merge bine pe muzică produsă pe grilă (tempo constant); pe înregistrări live bătăile se despart pe parcurs.
"""

import librosa
import numpy as np

from . import SR, AudioError
from .analyze import beat_times, parse_key
from .master import master
from .variants import stretch

BEATS_PER_BAR = 4
ENVELOPE_SR = 22050
ENVELOPE_HOP = 128  # 5,8 ms: destul de fin cât două tobe suprapuse să nu se audă dublat
ALIGN_SECONDS = 60
JOIN_SEC = 0.04
SECTIONS = 4  # A, B, A, B


def tempo_factor(bpm_from: float, bpm_to: float) -> float:
    """De câte ori trebuie accelerată piesa. 85 → 170 BPM înseamnă același ritm, deci factorul rămâne 1."""
    ratio = bpm_to / bpm_from
    return min((ratio, ratio / 2, ratio * 2), key=lambda r: abs(np.log2(r)))


def key_shift(key_from: str | None, key_to: str | None) -> int:
    """Semitonurile (între −6 și +5) care aduc `key_from` în `key_to` sau în relativa ei. 0 dacă nu le știm."""
    source, target = parse_key(key_from), parse_key(key_to)
    if source is None or target is None:
        return 0
    tonic = target[0]
    if source[1] != target[1]:  # major peste minor: țintim relativa (La minor ↔ Do major), care are aceleași note
        tonic += 3 if target[1] else -3
    shift = (tonic - source[0]) % 12
    return shift - 12 if shift > 5 else shift


def conform(audio: np.ndarray, bpm_from: float, bpm_to: float, key_from: str | None, key_to: str | None) -> np.ndarray:
    """Aduce piesa la tempo-ul și tonalitatea țintă."""
    return stretch(audio, tempo_pct=(tempo_factor(bpm_from, bpm_to) - 1) * 100, pitch_st=key_shift(key_from, key_to))


def bar_samples(bpm: float, bars: float = 1) -> int:
    return int(round(bars * BEATS_PER_BAR * 60.0 / bpm * SR))


def onset_envelope(audio: np.ndarray, seconds: float = ALIGN_SECONDS) -> np.ndarray:
    """Cât de „lovit” e sunetul în fiecare moment: vârfuri pe tobe, aproape zero între ele."""
    mono = librosa.resample(audio[:, : int(seconds * SR)].mean(axis=0), orig_sr=SR, target_sr=ENVELOPE_SR)
    envelope = librosa.onset.onset_strength(y=mono, sr=ENVELOPE_SR, hop_length=ENVELOPE_HOP)
    return envelope - envelope.mean()


def best_lag(reference: np.ndarray, other: np.ndarray, max_lag: int) -> int:
    """Câte eșantioane trebuie tăiate de la începutul lui `other` ca bătăile lui să cadă peste ale referinței."""
    ref, oth = onset_envelope(reference), onset_envelope(other)
    lags = int(max_lag / SR * ENVELOPE_SR / ENVELOPE_HOP)
    window = min(ref.size, oth.size - lags)
    if lags < 1 or window < 16:
        return 0
    scores = np.correlate(oth[: window + lags], ref[:window], mode="valid")
    return int(round(int(np.argmax(scores)) * ENVELOPE_HOP * SR / ENVELOPE_SR))


def match_level(audio: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Aduce `audio` la volumul mediu al referinței, ca vocea să stea peste el ca în piesa ei."""
    ours, theirs = float(np.sqrt(np.mean(audio**2))), float(np.sqrt(np.mean(reference**2)))
    if ours < 1e-6 or theirs < 1e-6:
        return audio
    return (audio * min(theirs / ours, 4.0)).astype(np.float32)


def fade_between(first: np.ndarray, second: np.ndarray, length: int) -> np.ndarray:
    """Două piste aliniate: începe cu prima și ajunge la a doua în `length` eșantioane (putere constantă)."""
    n = min(first.shape[-1], second.shape[-1])
    length = max(1, min(length, n))
    angle = np.linspace(0.0, np.pi / 2, length, dtype=np.float32)
    out = second[:, :n].copy()
    out[:, :length] = first[:, :length] * np.cos(angle) + second[:, :length] * np.sin(angle)
    return out


def fade_out(audio: np.ndarray, length: int) -> np.ndarray:
    length = max(1, min(length, audio.shape[-1]))
    out = audio.copy()
    out[:, -length:] *= np.cos(np.linspace(0.0, np.pi / 2, length, dtype=np.float32))
    return out


def vocals_over(vocals_a: np.ndarray, instrumental_a: np.ndarray, instrumental_b: np.ndarray, bpm: float,
                transition_bars: int = 16, start_sec: float = 0.0) -> np.ndarray:
    """Vocea lui A peste un fundal care pleacă de la instrumentalul lui A și ajunge, în `transition_bars`, la al lui B."""
    start = int(start_sec * SR)
    vocals, own = vocals_a[:, start:], instrumental_a[:, start:]
    if vocals.shape[-1] < SR:
        raise AudioError("Momentul de start e după sfârșitul piesei. Alege un start mai mic.")
    bar = bar_samples(bpm)
    other = instrumental_b[:, best_lag(own, instrumental_b, bar):]
    n = min(vocals.shape[-1], other.shape[-1])
    if n < SR:
        raise AudioError("A doua piesă e prea scurtă pentru un mashup.")
    other = match_level(other[:, :n], own[:, :n])
    bed = fade_between(own[:, :n], other, min(bar_samples(bpm, transition_bars), n // 2))
    out = vocals[:, :n] + bed
    return fade_out(out, bar) if n < vocals.shape[-1] else out  # B s-a terminat înaintea vocii: ieșim lin


def grid_origin(audio: np.ndarray) -> int:
    """Eșantionul primei bătăi. 0 dacă piesa nu are un ritm clar."""
    beats = beat_times(audio, max_seconds=ALIGN_SECONDS)
    return int(beats[0] * SR) if beats.size else 0


def loudest_section(audio: np.ndarray, length: int, bar: int, origin: int = 0) -> int:
    """Începutul celei mai puternice bucăți de `length` eșantioane, dintre cele care pornesc pe început de măsură."""
    starts = np.arange(origin % bar, audio.shape[-1] - length + 1, bar)
    if starts.size == 0:
        return 0
    energy = np.cumsum(np.concatenate([[0.0], (audio.astype(np.float64) ** 2).sum(axis=0)]))
    return int(starts[np.argmax(energy[starts + length] - energy[starts])])


def alternate(a: np.ndarray, b: np.ndarray, bpm: float, section_bars: int = 8) -> np.ndarray:
    """Refrenul lui A, apoi al lui B, de două ori. „Refren” = cea mai puternică bucată de `section_bars` măsuri."""
    bar = bar_samples(bpm)
    join = int(JOIN_SEC * SR)
    shortest = min(a.shape[-1], b.shape[-1]) - join
    bars = min(section_bars, shortest // bar)
    if bars < 1:
        raise AudioError("Piesele sunt prea scurte pentru un mashup pe refrene.")
    length = bars * bar
    b = match_level(b, a)
    parts = []
    for track in (a, b):
        start = max(join, loudest_section(track[:, join:], length, bar, grid_origin(track) - join) + join)
        parts.append(track[:, start - join: start + length])  # cu un pic înainte, pentru trecerea lină
    out = np.zeros((2, SECTIONS * length), dtype=np.float32)
    rise = np.sin(np.linspace(0.0, np.pi / 2, join, dtype=np.float32))
    for index in range(SECTIONS):
        part, at = parts[index % 2], index * length
        out[:, at: at + length] += part[:, join:]
        if index:  # secțiunea nouă intră peste ultimele 40 ms ale celei dinainte
            out[:, at - join: at] = out[:, at - join: at] * np.cos(np.arcsin(rise)) + part[:, :join] * rise
    return fade_out(out, join * 4)


MODES = ("vocals_a_instrumental_b", "alternate_choruses")


def needs(mode: str) -> dict[str, tuple[str, ...]]:
    """Ce piste trebuie citite pentru fiecare piesă: {"a": (...), "b": (...)}."""
    if mode == "vocals_a_instrumental_b":
        return {"a": ("vocals", "instrumental"), "b": ("instrumental",)}
    if mode == "alternate_choruses":
        return {"a": ("master",), "b": ("master",)}
    raise AudioError(f"Modul de mashup „{mode}” nu există.")


def mix(mode: str, a: dict[str, np.ndarray], other: np.ndarray, bpm: float, transition_bars: int = 16,
        start_sec: float = 0.0) -> np.ndarray:
    """Pistele lui A și pista lui B, deja adusă la tempo-ul și tonalitatea lui A → mashup-ul, înainte de mastering."""
    if mode == "vocals_a_instrumental_b":
        return vocals_over(a["vocals"], a["instrumental"], other, bpm, transition_bars, start_sec)
    needs(mode)
    return alternate(a["master"][:, int(start_sec * SR):], other, bpm, transition_bars)


def mashup(mode: str, a: dict[str, np.ndarray], b: np.ndarray, *, bpm_a: float, bpm_b: float, key_a: str | None,
           key_b: str | None, transition_bars: int = 16, start_sec: float = 0.0) -> tuple[np.ndarray, float]:
    """Tot drumul: B adus la A, mixul și masteringul. Întoarce audio-ul și volumul lui (LUFS)."""
    other = conform(b, bpm_b, bpm_a, key_b, key_a)
    return master(mix(mode, a, other, bpm_a, transition_bars, start_sec))
