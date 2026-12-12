import numpy as np
import pytest

from multivers_audio import SR, AudioError, analyze, mashup, master, synth

from conftest import dominant_hz, sine


@pytest.fixture(scope="module")
def b_song():
    """Do major, 100 BPM: relativa lui La minor, deci tonalitatea se potrivește fără transpunere."""
    return synth.song(100, 24, synth.DO_MAJOR, seed=1)


@pytest.mark.parametrize("bpm_from, bpm_to, expected", [(100, 128, 1.28), (128, 100, 0.78125), (64, 128, 1.0),
                                                        (170, 85, 1.0), (140, 75, 150 / 140)])
def test_factorul_de_tempo_alege_drumul_cel_mai_scurt(bpm_from, bpm_to, expected):
    assert mashup.tempo_factor(bpm_from, bpm_to) == pytest.approx(expected)


@pytest.mark.parametrize("key_from, key_to, shift", [
    ("La minor", "La minor", 0),
    ("Do major", "La minor", 0),      # relative: aceleași note
    ("Sol major", "Mi minor", 0),
    ("Re minor", "La minor", -5),
    ("Fa minor", "La minor", 4),
    ("Mi♭ minor", "La minor", -6),
    ("Do major", "Re major", 2),
    ("La minor", "Mi♭ major", 3),      # relativa lui Mi♭ major e Do minor
    (None, "La minor", 0),
    ("La minor", "necunoscută", 0),
])
def test_transpunerea_dintre_tonalități(key_from, key_to, shift):
    assert mashup.key_shift(key_from, key_to) == shift


def test_o_măsură_la_120_bpm_ține_două_secunde():
    assert mashup.bar_samples(120) == 2 * SR
    assert mashup.bar_samples(128, 16) == 30 * SR


def test_piesa_b_ajunge_la_tempo_ul_și_tonalitatea_lui_a(b_song):
    out = mashup.conform(b_song, 100, 128, "Do major", "La minor")
    assert out.shape[1] / SR == pytest.approx(24 / 1.28, abs=0.05)
    assert analyze.tempo(out) == pytest.approx(128, abs=0.3)
    assert analyze.key(out) == "Do major"  # netranspusă: e deja relativa lui La minor

    moved = mashup.conform(sine(440, 4), 100, 100, "La minor", "Si minor")
    assert dominant_hz(moved) == pytest.approx(440 * 2 ** (2 / 12), rel=0.01)


def test_bătăile_piesei_întârziate_sunt_puse_peste_ale_referinței(piesa):
    delay = int(0.3 * SR)
    late = np.concatenate([np.zeros((2, delay), dtype=np.float32), piesa], axis=1)
    lag = mashup.best_lag(piesa, late, mashup.bar_samples(128))
    beat = 60 / 128 * SR
    off = (lag - delay) % beat  # orice bătaie e bună: toba sintetică e la fel pe fiecare
    assert min(off, beat - off) < 0.010 * SR
    assert mashup.best_lag(piesa, piesa, mashup.bar_samples(128)) % beat < 0.010 * SR


def test_volumul_e_adus_la_cel_al_referinței():
    quiet, loud = sine(440, 1, 0.05), sine(440, 1, 0.4)
    assert np.sqrt((mashup.match_level(quiet, loud) ** 2).mean()) == pytest.approx(np.sqrt((loud**2).mean()) * 0.5, rel=0.01)  # cel mult ×4
    assert np.sqrt((mashup.match_level(loud, quiet) ** 2).mean()) == pytest.approx(np.sqrt((quiet**2).mean()), rel=0.01)
    silence = np.zeros((2, SR), dtype=np.float32)
    assert mashup.match_level(silence, loud) is silence


def test_trecerea_pleacă_de_la_prima_pistă_și_ajunge_la_a_doua():
    first, second = sine(220, 4), sine(880, 5)
    out = mashup.fade_between(first, second, 2 * SR)
    assert out.shape == first.shape
    assert dominant_hz(out[:, : SR // 4]) == pytest.approx(220, rel=0.05)
    assert np.allclose(out[:, 2 * SR:], second[:, 2 * SR: 4 * SR])
    middle = out[:, SR - 2000: SR + 2000]  # la jumătate, ambele se aud la fel de tare
    assert np.sqrt((middle**2).mean()) == pytest.approx(np.sqrt((first**2).mean()), rel=0.1)


def test_vocea_lui_a_rămâne_iar_fundalul_se_schimbă():
    vocals, own, other = sine(1500, 20, 0.1), sine(220, 20), sine(880, 30, 0.1)
    out = mashup.vocals_over(vocals, own, other, bpm=120, transition_bars=4)  # 4 măsuri = 8 s
    assert out.shape == vocals.shape
    start, end = out[:, :SR], out[:, -SR:]
    assert dominant_hz(start) == pytest.approx(220, rel=0.02)
    assert dominant_hz(end) == pytest.approx(880, rel=0.02)
    for part in (start, end):  # vocea e acolo de la început până la sfârșit
        spectrum = np.abs(np.fft.rfft(part.mean(axis=0)))
        assert spectrum[1500] > 0.2 * spectrum.max()


def test_mashup_ul_se_termină_lin_când_piesa_b_e_mai_scurtă():
    vocals, own, other = sine(1500, 20, 0.1), sine(220, 20), sine(880, 12)
    out = mashup.vocals_over(vocals, own, other, bpm=120, transition_bars=2)
    # B are 12 s; alinierea taie din începutul lui cel mult o măsură (2 s la 120 BPM). Pe un sinus fără bătăi,
    # tăietura poate cădea oriunde în măsură (pe Windows a ieșit alta decât pe Linux)
    assert 10 * SR <= out.shape[1] <= 12 * SR
    assert np.abs(out[:, -50:]).max() < 0.01


def test_startul_de_după_sfârșitul_piesei_e_refuzat():
    tone = sine(220, 5)
    with pytest.raises(AudioError, match="start"):
        mashup.vocals_over(tone, tone, tone, bpm=120, start_sec=30)


def test_refrenul_e_cea_mai_puternică_bucată_care_începe_pe_măsură():
    bar = mashup.bar_samples(120)
    audio = np.concatenate([sine(220, 6, 0.05), sine(220, 4, 0.5), sine(220, 6, 0.05)], axis=1)
    assert mashup.loudest_section(audio, 2 * bar, bar) == 3 * bar  # 6 s: începutul părții tari
    assert mashup.loudest_section(audio, 2 * bar, bar, origin=bar // 2) % bar == bar // 2
    assert mashup.loudest_section(audio[:, :bar], 2 * bar, bar) == 0  # prea scurt: de la început


def test_refrenele_alternează_a_b_a_b():
    a, b = sine(220, 30), sine(880, 30)
    out = mashup.alternate(a, b, bpm=120, section_bars=2)  # secțiuni de 4 s
    assert out.shape[1] == 16 * SR
    for index, hz in enumerate((220, 880, 220, 880)):
        middle = out[:, index * 4 * SR + SR: index * 4 * SR + 3 * SR]
        assert dominant_hz(middle) == pytest.approx(hz, rel=0.02)
    with pytest.raises(AudioError, match="prea scurte"):
        mashup.alternate(a[:, :SR], b, bpm=120, section_bars=2)


@pytest.mark.parametrize("mode", mashup.MODES)
def test_mashup_ul_complet_iese_masterizat_și_pe_ritmul_lui_a(piesa, b_song, mode):
    vocals, instrumental = piesa * 0.3, piesa * 0.7
    a = {"vocals": vocals, "instrumental": instrumental, "master": piesa}
    b = b_song * 0.7 if mode == "vocals_a_instrumental_b" else b_song
    out, lufs = mashup.mashup(mode, a, b, bpm_a=128, bpm_b=100, key_a="La minor", key_b="Do major", transition_bars=4)
    assert lufs == pytest.approx(master.TARGET_LUFS, abs=0.5)
    assert master.true_peak_db(out) <= master.CEILING_DB + 0.1
    assert analyze.tempo(out) == pytest.approx(128, abs=0.5)
    expected = 24 / 1.28 if mode == "vocals_a_instrumental_b" else 4 * 4 * 4 * 60 / 128
    assert out.shape[1] / SR == pytest.approx(expected, abs=2.0)


def test_modul_necunoscut_e_refuzat(piesa):
    with pytest.raises(AudioError, match="nu există"):
        mashup.needs("remix")
    assert mashup.needs("alternate_choruses") == {"a": ("master",), "b": ("master",)}
