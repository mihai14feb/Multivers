import importlib
import json
from datetime import UTC, datetime
from pathlib import Path

import fakeredis
import numpy as np
import pytest
from multivers_contracts import (
    JOB_FUNCTIONS,
    AnalyzeJob,
    MashupJob,
    MashupRequest,
    SeparateJob,
    Track,
    Variant,
    VariantJob,
    VariantParams,
    job_key,
    parse_state,
    stem_keys,
)
from multivers_contracts.storage import LocalClient, get_bytes, put_bytes

from multivers_audio import SR, AudioError, master, separate, synth, worker
from multivers_audio.audio_io import decode, encode_wav

from conftest import dominant_hz, sine

MOCKS = Path(__file__).parents[3] / "packages" / "contracts" / "mocks"
NOAPTE = Track.model_validate(json.loads((MOCKS / "track_noapte.json").read_text(encoding="utf-8")))
NOW = datetime(2026, 12, 12, tzinfo=UTC)
BUCKET = "multivers"


class Lab:
    """Redis fals și stocare pe disc într-un folder temporar, plus scurtături pentru teste."""

    def __init__(self, root: Path) -> None:
        self.redis, self.store = fakeredis.FakeStrictRedis(), LocalClient(root)
        self.store.make_bucket(BUCKET)
        self.steps: list[tuple[int, str]] = []
        pubsub = self.redis.pubsub()
        pubsub.subscribe(**{"jobs:*": lambda m: None})

    def ctx(self, job_id: str = "job_test") -> worker.Ctx:
        ctx = worker.Ctx(job_id, self.redis, self.store, BUCKET)
        step = ctx.step

        def recording(progress: int, text: str) -> None:
            self.steps.append((progress, text))
            step(progress, text)

        ctx.step = recording
        return ctx

    def put(self, key: str, audio: np.ndarray) -> None:
        put_bytes(self.store, BUCKET, key, encode_wav(audio, "FLOAT"), "audio/wav")

    def audio(self, key: str) -> np.ndarray:
        return decode(get_bytes(self.store, BUCKET, key))

    def state(self, job_id: str = "job_test") -> dict:
        return parse_state(self.redis.hgetall(job_key(job_id)))

    def texts(self) -> list[str]:
        return [text for _, text in self.steps]


@pytest.fixture
def lab(tmp_path, monkeypatch):
    monkeypatch.setenv("MULTIVERS_SEPARARE", "simplu")
    monkeypatch.delenv("MULTIVERS_SEPARARE_CACHE", raising=False)
    separate.reset()
    yield Lab(tmp_path)
    separate.reset()


def track(track_id: str = "trk_a", **changes) -> Track:
    return NOAPTE.model_copy(update={"id": track_id, "master_key": f"tracks/{track_id}/master.wav", "bpm": None,
                                     "key": None, "duration_sec": None, **changes})


def variant(kind: str, track_id: str = "trk_a", **params) -> Variant:
    return Variant(id=f"var_{kind}", track_id=track_id, type=kind, params=VariantParams(**params), status="queued",
                   audio_key=f"tracks/{track_id}/variants/{kind}.wav", created_at=NOW)


# --------------------------------------------------------------------------- analiza


def test_analiza_scrie_tempo_tonalitate_și_durată(lab, piesa):
    lab.put("tracks/trk_a/master.wav", piesa)
    worker.run_analyze(lab.ctx(), AnalyzeJob(track=track()))
    state = lab.state()
    assert state["status"] == "done" and state["progress"] == 100
    assert state["result"]["kind"] == "track"
    data = state["result"]["data"]
    assert (data["bpm"], data["key"], data["duration_sec"]) == (128.0, "La minor", 20.0)
    assert lab.texts() == ["Citesc masterul", "Analiză: tempo", "Analiză: tonalitate"]


def test_analiza_unei_piese_fără_ritm_păstrează_ce_se_știa(lab):
    lab.put("tracks/trk_a/master.wav", sine(440, 5))
    worker.run_analyze(lab.ctx(), AnalyzeJob(track=track(bpm=97.0)))
    data = lab.state()["result"]["data"]
    assert data["bpm"] == 97.0 and data["duration_sec"] == 5.0


# --------------------------------------------------------------------------- separarea


def test_separarea_scrie_cele_două_piste_care_împreună_dau_piesa(lab, piesa):
    lab.put("tracks/trk_a/master.wav", piesa)
    worker.run_separate(lab.ctx(), SeparateJob(track=track()))
    keys = stem_keys("trk_a")
    vocals, instrumental = lab.audio(keys["vocals"]), lab.audio(keys["instrumental"])
    assert vocals.shape == instrumental.shape == piesa.shape
    assert np.abs(vocals + instrumental - piesa).max() < 1e-6  # pistele sunt scrise fără tăiere și fără rotunjire
    assert lab.state()["status"] == "done" and lab.state()["result"]["kind"] == "track"
    assert "Separare piste · fără model" in lab.texts()


def test_aceeași_piesă_nu_trece_a_doua_oară_prin_model(lab, piesa, monkeypatch):
    lab.put("tracks/trk_a/master.wav", piesa)
    lab.put("tracks/trk_b/master.wav", piesa)  # același master, încărcat din nou ca altă piesă
    worker.run_separate(lab.ctx("job_1"), SeparateJob(track=track("trk_a")))
    monkeypatch.setattr(separate, "separate", lambda *a, **k: pytest.fail("nu trebuia separată din nou"))
    worker.run_separate(lab.ctx("job_2"), SeparateJob(track=track("trk_b")))
    assert lab.state("job_2")["status"] == "done"
    assert "Pistele acestei piese erau deja separate" in lab.texts()
    assert np.array_equal(lab.audio(stem_keys("trk_b")["vocals"]), lab.audio(stem_keys("trk_a")["vocals"]))


def test_fără_cache_piesa_e_separată_de_fiecare_dată(lab, piesa, monkeypatch):
    monkeypatch.setenv("MULTIVERS_SEPARARE_CACHE", "0")
    lab.put("tracks/trk_a/master.wav", piesa)
    worker.run_separate(lab.ctx("job_1"), SeparateJob(track=track()))
    calls = []
    real = separate.separate
    monkeypatch.setattr(separate, "separate", lambda *a, **k: calls.append(1) or real(*a, **k))
    worker.run_separate(lab.ctx("job_2"), SeparateJob(track=track()))
    assert calls == [1]


def test_rezultatul_unui_motor_de_rezervă_nu_e_păstrat_sub_numele_celui_bun(lab, piesa, monkeypatch):
    class Engine:
        name, label, model, device = "gpu:bun", "placa video", "bun.ckpt", "cuda"

    monkeypatch.setattr(separate, "engine", lambda: Engine())
    monkeypatch.setattr(separate, "separate",
                        lambda audio, progress=None: separate.Stems(audio * 0.5, audio * 0.5, "cpu:rezerva", 1.0))
    lab.put("tracks/trk_a/master.wav", piesa)
    worker.run_separate(lab.ctx(), SeparateJob(track=track()))
    assert lab.state()["status"] == "done"
    assert not list(Path(lab.store.root, BUCKET).rglob("cache/**/*.wav"))
    assert len(list(Path(lab.store.root, BUCKET).rglob("stems/*.wav"))) == 2


def test_progresul_separării_urcă_fără_să_inunde_redis(lab):
    throttle = worker.Throttle(lab.ctx(), "Separare piste · placa video", 12, 86)
    for i in range(1, 201):
        throttle(i / 200)
    values = [p for p, _ in lab.steps]
    assert values == sorted(set(values)) and values[-1] == 86 and 5 < len(values) < 40
    throttle(0.2)  # biblioteca reia bara de progres la fiecare trecere: nu dăm înapoi
    assert [p for p, _ in lab.steps] == values


def test_cheile_din_cache_sunt_nume_de_fișier_valide_și_pe_windows():
    keys = worker.cache_keys("ab" * 32, "model_bs_roformer_ep_317_sdr_12.9755.ckpt")
    assert keys["vocals"] == f"cache/stems/{'ab' * 16}/model-bs-roformer-ep-317-sdr-12-9755-ckpt/vocals.wav"
    assert not set(":*?\"<>|\\") & set("".join(keys.values()))


# --------------------------------------------------------------------------- variantele


def test_sped_up_iese_mai_scurt_masterizat_și_cu_tempo_ul_nou(lab, piesa):
    lab.put("tracks/trk_a/master.wav", piesa)
    job = VariantJob(track=track(bpm=128.0), variant=variant("sped_up", tempo_pct=20), stems=stem_keys("trk_a"))
    worker.run_variant(lab.ctx(), job)
    data = lab.state()["result"]["data"]
    assert lab.state()["result"]["kind"] == "variant"
    assert (data["status"], data["bpm"], data["audio_key"]) == ("ready", 153.6, "tracks/trk_a/variants/sped_up.wav")
    assert data["lufs"] == pytest.approx(-14.0, abs=0.5)
    assert data["duration_sec"] == pytest.approx(20 / 1.2, abs=0.05)
    stored = lab.audio(data["audio_key"])
    assert stored.shape[1] / SR == pytest.approx(data["duration_sec"], abs=0.01)
    assert master.lufs(stored) == pytest.approx(data["lufs"], abs=0.2)
    assert lab.texts() == ["Citesc pistele", "Schimb tempo-ul", "Mastering la −14 LUFS", "Salvez varianta"]


@pytest.mark.parametrize("kind, hz", [("acapella", 440), ("karaoke", 220)])
def test_acapella_și_karaoke_pleacă_de_la_pista_lor(lab, kind, hz):
    lab.put(stem_keys("trk_a")["vocals"], sine(440, 4))
    lab.put(stem_keys("trk_a")["instrumental"], sine(220, 4))
    worker.run_variant(lab.ctx(), VariantJob(track=track(), variant=variant(kind), stems=stem_keys("trk_a")))
    data = lab.state()["result"]["data"]
    assert dominant_hz(lab.audio(data["audio_key"])) == pytest.approx(hz, rel=0.01)
    assert data["bpm"] is None  # analiza nu a aflat tempo-ul: nu inventăm unul


def test_pista_lipsă_dă_un_mesaj_pe_înțeles(lab):
    with pytest.raises(AudioError, match="Pista de voce lipsește din stocare. Pornește din nou generarea variantelor."):
        worker.run_variant(lab.ctx(), VariantJob(track=track(), variant=variant("acapella"), stems=stem_keys("trk_a")))


# --------------------------------------------------------------------------- mashup-ul


@pytest.fixture
def two_tracks(lab, piesa):
    other = synth.song(100, 24, synth.DO_MAJOR, seed=1)
    for track_id, song in (("trk_a", piesa), ("trk_b", other)):
        lab.put(f"tracks/{track_id}/master.wav", song)
        lab.put(stem_keys(track_id)["vocals"], song * 0.3)
        lab.put(stem_keys(track_id)["instrumental"], song * 0.7)
    return track("trk_a", title="Noapte pe A2"), track("trk_b", title="Zori")


@pytest.mark.parametrize("mode", ["vocals_a_instrumental_b", "alternate_choruses"])
def test_mashup_ul_măsoară_singur_tempo_ul_dacă_analiza_lipsește(lab, two_tracks, mode):
    a, b = two_tracks
    request = MashupRequest(track_a_id=a.id, track_b_id=b.id, mode=mode, transition_bars=4)
    mix = variant("mashup").model_copy(update={"audio_key": "tracks/trk_a/variants/mashup_var_x.wav"})
    worker.run_mashup(lab.ctx(), MashupJob(request=request, track_a=a, track_b=b, variant=mix))
    data = lab.state()["result"]["data"]
    assert (data["status"], data["bpm"], data["audio_key"]) == ("ready", 128.0, "tracks/trk_a/variants/mashup_var_x.wav")
    assert data["lufs"] == pytest.approx(-14.0, abs=0.5)
    assert lab.audio(data["audio_key"]).shape[1] / SR == pytest.approx(data["duration_sec"], abs=0.01)
    assert lab.texts() == ["Citesc cele două piese", "Aliniez tempo-ul și tonalitatea", "Mixez tranziția",
                           "Mastering la −14 LUFS", "Salvez mashup-ul"]


def test_mashup_ul_cu_o_piesă_fără_ritm_spune_care(lab, two_tracks):
    a, b = two_tracks
    lab.put("tracks/trk_b/master.wav", sine(440, 10))
    request = MashupRequest(track_a_id=a.id, track_b_id=b.id, mode="alternate_choruses")
    with pytest.raises(AudioError, match="Nu am găsit un ritm clar în „Zori”"):
        worker.run_mashup(lab.ctx(), MashupJob(request=request, track_a=a, track_b=b, variant=variant("mashup")))


# --------------------------------------------------------------------------- intrările pentru RQ


def test_funcțiile_din_contract_există():
    ours = {path for _, path in JOB_FUNCTIONS.values() if path.startswith("multivers_audio.")}
    assert ours == {f"multivers_audio.worker.{name}" for name in ("analyze", "separate", "render_variant", "render_mashup")}
    for path in ours:
        module, name = path.rsplit(".", 1)
        assert callable(getattr(importlib.import_module(module), name))


def test_job_ul_pornit_de_rq_face_tot_drumul(lab, piesa, monkeypatch):
    monkeypatch.setattr(worker, "_connect", lambda: (lab.redis, lab.store, BUCKET))
    lab.put("tracks/trk_a/master.wav", piesa)
    worker.analyze("job_rq", AnalyzeJob(track=track()).model_dump(mode="json"))
    assert lab.state("job_rq")["status"] == "done" and lab.state("job_rq")["result"]["data"]["bpm"] == 128.0


def test_eroarea_ajunge_în_interfață_cu_mesajul_ei(lab, monkeypatch):
    monkeypatch.setattr(worker, "_connect", lambda: (lab.redis, lab.store, BUCKET))
    with pytest.raises(AudioError):
        worker.analyze("job_lipsa", AnalyzeJob(track=track()).model_dump(mode="json"))
    state = lab.state("job_lipsa")
    assert state["status"] == "failed"
    assert state["error"] == "Fișierul master lipsește din stocare. Încarcă din nou piesa."


def test_eroarea_neașteptată_trimite_omul_la_fereastra_worker_ului(lab, piesa, monkeypatch):
    monkeypatch.setattr(worker, "_connect", lambda: (lab.redis, lab.store, BUCKET))
    monkeypatch.setattr(worker.analysis, "tempo", lambda audio: 1 / 0)
    lab.put("tracks/trk_a/master.wav", piesa)
    with pytest.raises(ZeroDivisionError):
        worker.analyze("job_bug", AnalyzeJob(track=track()).model_dump(mode="json"))
    assert lab.state("job_bug")["error"] == "Worker-ul audio s-a oprit: division by zero. Detaliile sunt în fereastra lui."
