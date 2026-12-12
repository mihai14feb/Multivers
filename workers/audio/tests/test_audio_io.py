import io

import numpy as np
import pytest
import soundfile as sf

from multivers_audio import SR, AudioError, audio_io

from conftest import dominant_hz, sine


def _wav(audio: np.ndarray, sr: int, fmt: str = "WAV", subtype: str = "PCM_16") -> bytes:
    buf = io.BytesIO()
    sf.write(buf, audio.T, sr, format=fmt, subtype=subtype)
    return buf.getvalue()


def test_wav_dus_întors_păstrează_sunetul(piesa):
    back = audio_io.decode(audio_io.encode_wav(piesa))
    assert back.shape == piesa.shape and back.dtype == np.float32
    assert np.abs(back - np.clip(piesa, -1, 1)).max() < 1e-3  # pasul de cuantizare la 16 biți


def test_mono_devine_stereo_iar_48_khz_devine_44_1():
    tone = (0.3 * np.sin(2 * np.pi * 440 * np.arange(48000 * 2) / 48000)).astype(np.float32)[None, :]
    audio = audio_io.decode(_wav(tone, 48000))
    assert audio.shape == (2, SR * 2)
    assert np.array_equal(audio[0], audio[1])
    assert dominant_hz(audio) == pytest.approx(440, rel=0.01)


def test_flac_se_citește_la_fel_ca_wav():
    tone = sine(440, 1)
    assert np.abs(audio_io.decode(_wav(tone, SR, "FLAC")) - audio_io.decode(_wav(tone, SR))).max() < 1e-4


def test_din_mai_multe_canale_rămân_primele_două():
    six = np.stack([sine(440, 1)[0] * (i + 1) / 6 for i in range(6)])
    assert np.allclose(audio_io.to_stereo(six), six[:2])


@pytest.mark.parametrize("data", [b"", b"nu e audio", b"RIFF" + b"\x00" * 64])
def test_fișierul_stricat_dă_un_mesaj_pe_înțeles(data):
    with pytest.raises(AudioError, match="WAV sau FLAC|gol"):
        audio_io.decode(data)


def test_valorile_peste_1_sunt_tăiate_la_scriere():
    loud = sine(440, 1, amplitude=1.5)
    assert np.abs(audio_io.decode(audio_io.encode_wav(loud))).max() <= 1.0


def test_pistele_în_virgulă_mobilă_păstrează_vârfurile_peste_0_dbfs():
    loud = sine(440, 1, amplitude=1.5)
    assert np.array_equal(audio_io.decode(audio_io.encode_wav(loud, "FLOAT")), loud)
