import numpy as np
import pytest

from multivers_audio import SR, synth


@pytest.fixture(scope="session")
def piesa() -> np.ndarray:
    """La minor, 128 BPM, 20 de secunde."""
    return synth.song(128, 20, synth.LA_MINOR)


def dominant_hz(audio: np.ndarray, low: float = 20.0, high: float = 20000.0) -> float:
    """Frecvența cu cea mai multă energie, între `low` și `high`."""
    mono = audio.mean(axis=0)
    spectrum = np.abs(np.fft.rfft(mono * np.hanning(mono.size)))
    freqs = np.fft.rfftfreq(mono.size, 1 / SR)
    band = (freqs >= low) & (freqs <= high)
    return float(freqs[band][np.argmax(spectrum[band])])


def band_db(audio: np.ndarray, low: float, high: float) -> float:
    """Energia dintr-o bandă de frecvențe, în dB."""
    mono = audio.mean(axis=0)
    power = np.abs(np.fft.rfft(mono)) ** 2
    freqs = np.fft.rfftfreq(mono.size, 1 / SR)
    return float(10 * np.log10(power[(freqs >= low) & (freqs <= high)].sum() + 1e-20))


def sine(hz: float, seconds: float, amplitude: float = 0.3) -> np.ndarray:
    tone = amplitude * np.sin(2 * np.pi * hz * np.arange(int(seconds * SR)) / SR)
    return np.stack([tone, tone]).astype(np.float32)
