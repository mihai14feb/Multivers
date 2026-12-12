"""Citirea și scrierea audio din și în octeți (WAV, FLAC), fără fișiere temporare."""

import io

import librosa
import numpy as np
import soundfile as sf

from . import SR, AudioError


def decode(data: bytes) -> np.ndarray:
    """Octeții unui WAV sau FLAC → stereo float32 (2, n) la 44,1 kHz."""
    try:
        frames, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
    except Exception as exc:
        raise AudioError("Fișierul audio nu poate fi citit. Încarcă un WAV sau FLAC valid.") from exc
    if frames.shape[0] == 0:
        raise AudioError("Fișierul audio e gol. Încarcă din nou masterul.")
    audio = to_stereo(frames.T)
    if sr != SR:
        audio = librosa.resample(audio, orig_sr=sr, target_sr=SR, axis=-1)
    return np.ascontiguousarray(audio, dtype=np.float32)


def to_stereo(audio: np.ndarray) -> np.ndarray:
    """(n,), (1, n) sau (c, n) → (2, n). Mono se dublează; din mai multe canale rămân primele două."""
    audio = np.atleast_2d(np.asarray(audio, dtype=np.float32))
    if audio.shape[0] == 1:
        return np.repeat(audio, 2, axis=0)
    return audio[:2]


def encode_wav(audio: np.ndarray, subtype: str = "PCM_16") -> bytes:
    """Stereo float32 (2, n) → octeții unui WAV la 44,1 kHz.

    PCM_16 pentru variante (se ascultă în browser). FLOAT pentru pistele separate: o pistă poate trece de 0 dBFS
    chiar dacă piesa nu trece, iar un format întreg ar tăia vârfurile și vocea + instrumentalul n-ar mai da piesa.
    """
    buf = io.BytesIO()
    frames = audio.T if subtype == "FLOAT" else np.clip(audio, -1.0, 1.0).T
    sf.write(buf, frames, SR, format="WAV", subtype=subtype)
    return buf.getvalue()


def duration_sec(audio: np.ndarray) -> float:
    return audio.shape[-1] / SR
