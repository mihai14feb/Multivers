import os

import numpy as np
import pytest

from multivers_audio import SR, AudioError, models, separate, synth
from multivers_audio.separate import LADDER, MemoryProblem, Rung

from conftest import band_db, sine


class FakeEngine:
    """Un „model” care întoarce jumătate din piesă drept voce."""

    def __init__(self, device="cpu", fail: Exception | None = None, precision="fp32", segment=None):
        self.device, self.fail, self.precision, self.segment = device, fail, precision, segment
        self.model, self.sep, self.calls = "fals.ckpt", object(), 0

    name = property(lambda self: f"{'gpu' if self.device == 'cuda' else 'cpu'}:fals")
    label = property(lambda self: "placa video" if self.device == "cuda" else "procesor")

    def run(self, audio, progress=None):
        self.calls += 1
        if self.fail:
            raise self.fail
        if progress:
            progress(1.0)
        return audio * 0.5, audio * 0.5


@pytest.fixture(autouse=True)
def curat(monkeypatch):
    monkeypatch.delenv("MULTIVERS_SEPARARE", raising=False)
    monkeypatch.delenv("MULTIVERS_SEPARARE_TREAPTA", raising=False)
    separate.reset()
    yield
    separate.reset()


def no_gpu(*args, **kwargs):
    raise AudioError("fără placă video")


# --------------------------------------------------------------------------- motorul simplu


def test_separarea_simplă_dă_înapoi_exact_piesa(piesa):
    vocals, instrumental = separate.simple(piesa)
    assert vocals.shape == instrumental.shape == piesa.shape
    assert np.abs(vocals + instrumental - piesa).max() < 1e-6


def test_separarea_simplă_ia_vocea_din_centru_și_lasă_basul_în_instrumental():
    center, bass = sine(1000, 3), sine(60, 3)
    side = sine(3000, 3)
    side[1] *= -1  # doar pe laterale: nu poate fi voce
    vocals, instrumental = separate.simple(center + bass + side)
    assert band_db(vocals, 900, 1100) > band_db(instrumental, 900, 1100) + 20
    assert band_db(instrumental, 40, 80) > band_db(vocals, 40, 80) + 20
    assert np.abs(vocals[0] - vocals[1]).max() < 1e-6  # vocea simplă e mono, deci nimic din laterale


# --------------------------------------------------------------------------- setările


def test_modul_de_separare_vine_din_mediu(monkeypatch):
    assert separate.mode() == "auto"
    monkeypatch.setenv("MULTIVERS_SEPARARE", " GPU ")
    assert separate.mode() == "gpu"
    monkeypatch.setenv("MULTIVERS_SEPARARE", "turbo")
    with pytest.raises(AudioError, match="auto, gpu, cpu, simplu"):
        separate.mode()


@pytest.mark.parametrize("value, expected", [("4", 4), ("1", 2), ("99", 8), ("mult", 2), ("", 2)])
def test_suprapunerea_ferestrelor_rămâne_în_limite(monkeypatch, value, expected):
    monkeypatch.setenv("MULTIVERS_SEPARARE_OVERLAP", value)
    assert separate.overlap() == expected


def test_treapta_fixată_din_mediu(monkeypatch):
    assert separate.forced_rung() is None
    monkeypatch.setenv("MULTIVERS_SEPARARE_TREAPTA", "fp16:401")
    assert separate.forced_rung() == Rung("fp16", 401)
    monkeypatch.setenv("MULTIVERS_SEPARARE_TREAPTA", "autocast")
    assert separate.forced_rung() == Rung("autocast", None)
    monkeypatch.setenv("MULTIVERS_SEPARARE_TREAPTA", "fp8")
    with pytest.raises(AudioError, match="fp16, autocast:401"):
        separate.forced_rung()


# --------------------------------------------------------------------------- progresul și forma pistelor


def test_progresul_bibliotecii_ajunge_la_noi():
    seen = []
    separate._Hook.callback = seen.append
    try:
        assert list(separate._Hook.tqdm(range(4))) == [0, 1, 2, 3]
    finally:
        separate._Hook.callback = None
    assert seen == [0.25, 0.5, 0.75, 1.0]


def test_o_eroare_la_raportare_nu_oprește_separarea():
    def broken(_):
        raise RuntimeError("Redis a căzut")

    separate._Hook.callback = broken
    try:
        assert list(separate._Hook.tqdm([1, 2])) == [1, 2]
    finally:
        separate._Hook.callback = None


def test_pista_modelului_e_adusă_la_lungimea_piesei():
    stem = np.ones((10, 2), dtype=np.float32)
    assert separate._fit(stem, 8).shape == (2, 8)
    padded = separate._fit(stem, 12)
    assert padded.shape == (2, 12) and not padded[:, 10:].any()
    with pytest.raises(AudioError, match="pista de voce"):
        separate._fit(None, 8)


# --------------------------------------------------------------------------- scara plăcii video


def climb(results: dict, min_speed=3.0):
    """Rulează scara cu rezultate date: treaptă → viteză sau excepție. Întoarce și ordinea încercărilor."""
    tried, released = [], []

    def build(rung):
        tried.append(rung)
        return rung

    def probe(rung):
        outcome = results.get(rung, RuntimeError("nu merge"))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    engine, rung, speed, errors = separate.climb(LADDER, build, probe, min_speed, lambda: released.append(1))
    return rung, speed, tried, errors


def test_scara_începe_cu_cea_mai_bună_treaptă():
    rung, speed, tried, errors = climb({Rung("fp16"): 20.0})
    assert rung == Rung("fp16") and speed == 20.0 and tried == [Rung("fp16")] and errors == []


def test_fără_memorie_trece_direct_la_o_fereastră_mai_scurtă():
    # ca pe o placă de 4 GB: ferestrele de 8 s nu încap, cele de 4 s merg
    oom = RuntimeError("CUDA out of memory. Tried to allocate 1.2 GiB")
    rung, _, tried, errors = climb({Rung("fp16"): oom, Rung("fp16", 401): 9.0})
    assert rung == Rung("fp16", 401)
    assert tried == [Rung("fp16"), Rung("fp16", 401)]  # nu a mai încercat autocast și fp32 pe 8 s
    assert "out of memory" in errors[0]


def test_memoria_mutată_pe_ram_se_vede_ca_problemă_de_memorie():
    spill = MemoryProblem("are nevoie de 4.6 GB din 4.0 GB de memorie video")
    rung, _, tried, _ = climb({Rung("fp16"): spill, Rung("fp16", 401): spill, Rung("fp16", 256): 6.0})
    assert rung == Rung("fp16", 256) and len(tried) == 3


def test_precizia_refuzată_încearcă_următoarea_precizie_pe_aceeași_fereastră():
    rung, _, tried, _ = climb({Rung("fp16"): AudioError("biblioteca a refuzat"), Rung("autocast"): 15.0})
    assert rung == Rung("autocast") and tried == [Rung("fp16"), Rung("autocast")]


def test_treapta_suspect_de_lentă_e_sărită_dar_ținută_minte():
    rung, speed, tried, errors = climb({Rung("fp16"): 1.4, Rung("fp16", 401): 8.0})
    assert rung == Rung("fp16", 401) and speed == 8.0
    assert "doar de 1.4 ori" in errors[0]


def test_dacă_nimic_nu_e_rapid_rămâne_cea_mai_rapidă_care_a_mers():
    rung, speed, tried, _ = climb({Rung("fp16"): 1.2, Rung("fp16", 401): 2.5, Rung("fp16", 256): 2.0})
    assert rung == Rung("fp16", 401) and speed == 2.5
    assert tried[-1] == Rung("fp16", 401)  # reîncărcată la final


def test_dacă_nimic_nu_merge_nici_în_timp_real_placa_e_abandonată():
    with pytest.raises(AudioError, match="nu a pornit pe placa video"):
        climb({Rung("fp16"): 0.4, Rung("fp16", 401): 0.6, Rung("fp16", 256): 0.8})
    with pytest.raises(AudioError, match="nu merge"):
        climb({})


def test_eroarea_de_memorie_e_recunoscută():
    assert separate.is_memory_error(MemoryProblem("x"))
    assert separate.is_memory_error(RuntimeError("CUDA error: out of memory"))
    assert not separate.is_memory_error(RuntimeError("no kernel image is available"))


# --------------------------------------------------------------------------- alegerea motorului


def test_fără_placă_video_modul_auto_ia_procesorul(monkeypatch, piesa):
    cpu = FakeEngine()
    monkeypatch.setattr(separate, "_gpu_engine", no_gpu)
    monkeypatch.setattr(separate, "_cpu_engine", lambda: cpu)
    stems = separate.separate(piesa)
    assert stems.engine == "cpu:fals" and separate.engine() is cpu
    assert separate.notes() == ["placa video: fără placă video"]
    separate.separate(piesa)
    assert cpu.calls == 2  # același motor, încărcat o singură dată


def test_fără_niciun_model_modul_auto_ajunge_la_separarea_simplă(monkeypatch, piesa):
    monkeypatch.setattr(separate, "_gpu_engine", no_gpu)
    monkeypatch.setattr(separate, "_cpu_engine", no_gpu)
    stems = separate.separate(piesa)
    assert stems.engine == "simplu" and separate.engine_name() == "simplu"
    assert len(separate.notes()) == 2


def test_modul_gpu_nu_acceptă_altceva(monkeypatch, piesa):
    monkeypatch.setenv("MULTIVERS_SEPARARE", "gpu")
    monkeypatch.setattr(separate, "_gpu_engine", no_gpu)
    monkeypatch.setattr(separate, "_cpu_engine", lambda: FakeEngine())
    with pytest.raises(AudioError, match="placa video nu a pornit"):
        separate.separate(piesa)


def test_modul_simplu_nu_încarcă_niciun_model(monkeypatch, piesa):
    monkeypatch.setenv("MULTIVERS_SEPARARE", "simplu")
    monkeypatch.setattr(separate, "_gpu_engine", lambda: pytest.fail("nu trebuia încărcat"))
    monkeypatch.setattr(separate, "_cpu_engine", lambda: pytest.fail("nu trebuia încărcat"))
    assert separate.separate(piesa).engine == "simplu"


def test_placa_care_cedează_la_o_piesă_trece_pe_ferestre_mai_scurte(monkeypatch, piesa):
    broken = FakeEngine("cuda", RuntimeError("CUDA out of memory"), "fp16", None)
    smaller = FakeEngine("cuda", None, "fp16", 401)
    asked = []

    def gpu(below=None):
        asked.append(below)
        return broken if below is None else smaller

    monkeypatch.setattr(separate, "_gpu_engine", gpu)
    stems = separate.separate(piesa)
    assert stems.engine == "gpu:fals" and smaller.calls == 1
    assert asked == [None, Rung("fp16", None)]
    assert separate.engine() is smaller  # job-urile următoare rămân pe treapta care merge


def test_placa_care_cedează_de_tot_lasă_job_ul_pe_procesor(monkeypatch, piesa):
    broken = FakeEngine("cuda", RuntimeError("CUDA out of memory"))
    cpu = FakeEngine()
    monkeypatch.setattr(separate, "_gpu_engine", lambda below=None: broken if below is None else no_gpu())
    monkeypatch.setattr(separate, "_cpu_engine", lambda: cpu)
    assert separate.separate(piesa).engine == "cpu:fals"
    assert separate.engine() is cpu


def test_eroarea_pe_procesor_nu_e_ascunsă(monkeypatch, piesa):
    monkeypatch.setenv("MULTIVERS_SEPARARE", "cpu")
    monkeypatch.setattr(separate, "_cpu_engine", lambda: FakeEngine(fail=RuntimeError("model stricat")))
    with pytest.raises(RuntimeError, match="model stricat"):
        separate.separate(piesa)


# --------------------------------------------------------------------------- modelul adevărat (opțional, lent)


@pytest.mark.skipif(os.environ.get("MULTIVERS_TEST_MODEL") != "1" or not models.is_present(models.CPU_MODEL),
                    reason="pornește-l cu MULTIVERS_TEST_MODEL=1, cu modelul de procesor descărcat")
def test_modelul_de_procesor_separă_și_raportează_progresul(monkeypatch):
    monkeypatch.setenv("MULTIVERS_SEPARARE", "cpu")
    clip, seen = synth.song(128, 12), []
    stems = separate.separate(clip, seen.append)
    assert stems.engine.startswith("cpu:UVR-MDX-NET-Voc_FT")
    assert np.abs(stems.vocals + stems.instrumental - clip).max() < 1e-5
    assert seen and seen[-1] == 1.0
    # piesa sintetică nu are voce adevărată: modelul trebuie să lase aproape tot în instrumental
    assert np.sqrt((stems.vocals**2).mean()) < 0.1 * np.sqrt((clip**2).mean())
    assert stems.vocals.shape == clip.shape and SR == 44100
