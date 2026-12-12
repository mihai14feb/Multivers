import numpy as np
import pytest

from multivers_audio import SR, AudioError, master, variants

from conftest import band_db, dominant_hz, sine


def test_sped_up_scurtează_piesa_și_păstrează_înălțimea():
    tone = sine(440, 10)
    out = variants.stretch(tone, tempo_pct=20)
    assert out.shape[1] / SR == pytest.approx(10 / 1.2, abs=0.02)
    assert dominant_hz(out) == pytest.approx(440, rel=0.01)


def test_slowed_lungește_piesa_și_coboară_înălțimea_cu_semitonurile_cerute():
    tone = sine(440, 10)
    out = variants.stretch(tone, tempo_pct=-18, pitch_st=-2)
    assert out.shape[1] / SR == pytest.approx(10 / 0.82, abs=0.02)
    assert dominant_hz(out) == pytest.approx(440 * 2 ** (-2 / 12), rel=0.01)


def test_fără_schimbări_sunetul_rămâne_neatins(piesa):
    assert variants.stretch(piesa) is piesa
    assert variants.bass_boost(piesa, 0) is piesa
    assert variants.reverb(piesa, 0) is piesa
    assert variants.apply_params(piesa) is piesa


def test_tempo_imposibil_e_refuzat_cu_mesaj(piesa):
    with pytest.raises(AudioError, match="Tempo-ul"):
        variants.stretch(piesa, tempo_pct=-95)


def test_bass_boost_ridică_doar_basul():
    low, high = sine(50, 4), sine(2000, 4)
    assert band_db(variants.bass_boost(low, 6), 30, 80) - band_db(low, 30, 80) == pytest.approx(6.0, abs=1.0)
    assert band_db(variants.bass_boost(high, 6), 1500, 2500) - band_db(high, 1500, 2500) == pytest.approx(0.0, abs=0.3)


def test_reverbul_lasă_o_coadă_după_ultimul_sunet():
    burst = np.zeros((2, SR * 2), dtype=np.float32)
    burst[:, : SR // 2] = sine(440, 0.5)
    out = variants.reverb(burst, 35)
    assert out.shape[1] >= burst.shape[1]
    after = out[:, int(0.6 * SR): int(1.2 * SR)]  # după ce sunetul s-a oprit
    assert np.abs(after).max() > 0.005 and not burst[:, int(0.6 * SR): int(1.2 * SR)].any()
    dry = variants.reverb(burst, 100)[:, : SR // 2]
    assert np.abs(variants.reverb(burst, 1)[:, : SR // 2] - burst[:, : SR // 2]).max() < 0.05  # 1 %: aproape neschimbat
    assert np.abs(dry - burst[:, : SR // 2]).max() > 0.1  # 100 %: doar sunetul reverberat


def test_coada_de_liniște_e_tăiată_dar_piesa_nu():
    audio = np.zeros((2, 1000), dtype=np.float32)
    audio[:, :300] = 0.5
    assert variants.trim_tail(audio, keep=100).shape[1] == 300
    assert variants.trim_tail(audio, keep=600).shape[1] == 600


@pytest.mark.parametrize("params, seconds", [
    ({"tempo_pct": 20}, 20 / 1.2),
    ({"tempo_pct": -18, "pitch_st": -2, "reverb_mix_pct": 35}, 20 / 0.82),
    ({"bass_db": 6}, 20.0),
    ({}, 20.0),
])
def test_varianta_iese_masterizată_cu_durata_așteptată(piesa, params, seconds):
    out, lufs = variants.render(piesa, **params)
    duration = out.shape[1] / SR
    tail = variants.REVERB_TAIL_SEC if params.get("reverb_mix_pct") else 0
    assert seconds - 0.05 <= duration <= seconds + tail + 0.05
    assert lufs == pytest.approx(master.TARGET_LUFS, abs=0.5)
    assert master.true_peak_db(out) <= master.CEILING_DB + 0.1


def test_din_ce_se_face_fiecare_variantă():
    assert variants.source_for("acapella") == "vocals" and variants.source_for("karaoke") == "instrumental"
    for kind in ("sped_up", "slowed_reverb", "bass_boost"):
        assert variants.source_for(kind) == "master"
