import numpy as np
import soundfile as sf

from multivers_clips import beat_times, best_start, pick_start

HOP = 0.1


def test_alege_partea_cu_energie_si_porneste_pe_beat():
    energy = np.full(600, 0.1)
    energy[200:400] = 1.0  # „refrenul” între 20 s și 40 s
    onset = np.zeros(600)
    beats = np.arange(0.3, 60, 0.8)
    start = pick_start(energy, onset, HOP, beats, window_sec=15)
    assert 20 <= start <= 25.1
    assert np.isclose(beats, start).any()


def test_piesa_mai_scurta_decat_fereastra_porneste_de_la_zero():
    assert pick_start(np.ones(50), np.ones(50), HOP, np.array([1.0, 2.0]), window_sec=15) == 0.0


def test_fara_beat_uri_tot_gaseste_partea_tare():
    energy = np.full(600, 0.1)
    energy[300:500] = 1.0
    start = pick_start(energy, np.zeros(600), HOP, np.array([]), window_sec=15)
    assert 30 <= start <= 35


def test_fereastra_nu_iese_din_piesa():
    energy = np.linspace(0, 1, 600)  # cea mai tare parte e chiar la final
    start = pick_start(energy, np.zeros(600), HOP, np.arange(0, 60, 0.5), window_sec=15)
    assert start <= 45.0


def test_beat_times_gaseste_ritmul(tmp_path):
    sr, bpm = 22050, 120
    t = np.arange(sr * 10) / sr
    k = t % (60 / bpm)
    path = tmp_path / "ritm.wav"
    sf.write(path, 0.7 * np.sin(2 * np.pi * 60 * k) * np.exp(-12 * k), sr)
    beats = beat_times(path)
    assert len(beats) >= 12
    assert abs(np.median(np.diff(beats)) - 0.5) < 0.05


def test_best_start_pe_un_wav_cu_drop(tmp_path):
    sr, bpm = 22050, 120
    t = np.arange(sr * 40) / sr
    y = 0.03 * np.sin(2 * np.pi * 220 * t)
    k = (t - 16) % (60 / bpm)
    y += np.where(t >= 16, 0.7 * np.sin(2 * np.pi * 60 * k) * np.exp(-12 * k), 0)  # tobele intră la 16 s
    path = tmp_path / "piesa.wav"
    sf.write(path, y, sr)
    start = best_start(path, window_sec=15)
    assert 15.0 <= start <= 25.0
