import numpy as np
import pytest

from multivers_audio import SR, analyze, synth


@pytest.mark.parametrize("bpm, chords, key", [
    (128, synth.LA_MINOR, "La minor"),
    (100, synth.DO_MAJOR, "Do major"),
    (87.5, synth.FA_MINOR, "Fa minor"),
])
def test_tempo_si_tonalitate_pe_piese_cunoscute(bpm, chords, key):
    result = analyze.analyze(synth.song(bpm, 30, chords))
    assert result.bpm == pytest.approx(bpm, abs=0.3)
    assert result.key == key
    assert result.duration_sec == 30.0


def test_tempo_din_bătăi_e_media_pe_toată_piesa():
    beats = 0.37 + np.arange(64) * (60 / 128)
    jitter = np.random.default_rng(0).normal(0, 0.008, beats.size)  # bătăile detectate nu cad perfect
    assert analyze.tempo_from_beats(beats + jitter) == 128.0
    assert analyze.tempo_from_beats(0.1 + np.arange(40) * (60 / 87.5)) == 87.5
    assert analyze.tempo_from_beats(np.arange(5) * 0.5) is None  # prea puține bătăi


def test_tempo_dublu_sau_înjumătățit_ajunge_în_intervalul_obișnuit():
    assert analyze.fold_bpm(60) == 120
    assert analyze.fold_bpm(256) == 128
    assert analyze.fold_bpm(128) == 128


def test_liniștea_nu_are_tempo_și_nici_tonalitate():
    silence = np.zeros((2, SR * 5), dtype=np.float32)
    result = analyze.analyze(silence)
    assert result.bpm is None and result.key is None and result.duration_sec == 5.0


def test_numele_tonalităților_sunt_cele_din_api():
    # aceleași nume ca în apps/api/app/services/music.py (roata Camelot)
    assert analyze.key_name(8, False) == "La♭ major" and analyze.key_name(8, True) == "Sol# minor"
    assert analyze.key_name(1, False) == "Re♭ major" and analyze.key_name(1, True) == "Do# minor"
    for pitch in range(12):
        for minor in (False, True):
            assert analyze.parse_key(analyze.key_name(pitch, minor)) == (pitch, minor)
    assert analyze.parse_key("Sol♭ major") == (6, False)
    assert analyze.parse_key("necunoscută") is None and analyze.parse_key(None) is None


def test_tonalitatea_din_profilul_notelor():
    assert analyze.key_from_chroma(np.roll(analyze.MAJOR_PROFILE, 7)) == "Sol major"
    assert analyze.key_from_chroma(np.roll(analyze.MINOR_PROFILE, 2)) == "Re minor"
    assert analyze.key_from_chroma(np.ones(12)) is None  # toate notele la fel: nicio tonalitate
