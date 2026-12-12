import numpy as np
import pytest

from multivers_audio import SR, master

from conftest import sine


def test_lufs_pe_un_semnal_cunoscut():
    # un sinus de 997 Hz la −20 dBFS pe ambele canale are −20 LUFS + 3 dB (două canale) − 3 dB (RMS-ul sinusului)
    tone = sine(997, 5, amplitude=10 ** (-20 / 20))
    assert master.lufs(tone) == pytest.approx(-20.0, abs=0.3)
    assert master.lufs(np.zeros((2, SR * 2), dtype=np.float32)) == master.SILENCE_LUFS
    assert master.lufs(tone[:, :1000]) == master.SILENCE_LUFS  # prea scurt ca să fie măsurat


def test_vârful_adevărat_e_peste_vârful_eșantioanelor():
    # un sinus la un sfert din frecvența de eșantionare, cu faza la 45°: eșantioanele ratează vârful cu 3 dB
    n = np.arange(SR)
    tone = np.sin(2 * np.pi * (SR / 4) * n / SR + np.pi / 4).astype(np.float32)
    audio = np.stack([tone, tone])
    assert 20 * np.log10(np.abs(audio).max()) == pytest.approx(-3.0, abs=0.1)
    assert master.true_peak_db(audio) == pytest.approx(0.0, abs=0.3)


@pytest.mark.parametrize("amplitude", [0.02, 0.3, 0.99])
def test_masteringul_aduce_volumul_la_țintă_și_vârful_sub_plafon(piesa, amplitude):
    quiet_or_loud = piesa * (amplitude / np.abs(piesa).max())
    out, measured = master.master(quiet_or_loud)
    assert measured == pytest.approx(master.TARGET_LUFS, abs=0.5)
    assert master.lufs(out) == pytest.approx(measured, abs=0.1)
    assert master.true_peak_db(out) <= master.CEILING_DB + 0.1
    assert out.shape == piesa.shape and out.dtype == np.float32


def test_liniștea_rămâne_liniște():
    silence = np.zeros((2, SR * 3), dtype=np.float32)
    out, measured = master.master(silence)
    assert measured == master.SILENCE_LUFS and not out.any()


def test_zgomotul_de_fond_nu_e_ridicat_la_nesfârșit():
    hiss = (np.random.default_rng(0).normal(0, 1e-5, (2, SR * 3))).astype(np.float32)  # sub −90 dBFS
    out, _ = master.master(hiss)
    assert np.abs(out).max() <= np.abs(hiss).max() * 10 ** (master.MAX_BOOST_DB / 20) * 1.01
