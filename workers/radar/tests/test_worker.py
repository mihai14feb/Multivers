import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from multivers_contracts import RadarScanJob, Track, parse_state

from multivers_radar import worker
from multivers_radar.classify import Classifier
from multivers_radar.search import Candidate, SearchReport

MOCKS = Path(__file__).parents[3] / "packages" / "contracts" / "mocks"
TRACK = Track.model_validate(json.loads((MOCKS / "track_noapte.json").read_text(encoding="utf-8")))
NOW = datetime(2026, 12, 12, tzinfo=UTC)


class FakeRedis:
    def __init__(self):
        self.hashes, self.published = {}, []

    def pipeline(self):
        return self

    def hset(self, key, mapping):
        self.hashes.setdefault(key, {}).update(mapping)

    def publish(self, channel, message):
        self.published.append(json.loads(message))

    def execute(self):
        pass


def cand(i, title, views, channel="c"):
    return Candidate(
        youtube_id=f"vid{i}",
        url=f"https://www.youtube.com/watch?v=vid{i}",
        title=title,
        description="",
        channel=channel,
        channel_id=f"UC{channel}",
        published_at="",
        views=views,
        channel_subscribers=10,
    )


class FakeSearcher:
    def __init__(self, candidates, skipped=()):
        self.report = SearchReport(candidates, [], ["sped up"], list(skipped))

    def search_track(self, title):
        return self.report


CANDIDATES = [
    cand(1, "Noapte pe A2 sped up", 1000),
    cand(2, "Noapte pe A2 8D", 50),
    cand(3, "Noapte pe A2 slowed", None),
]


def test_scan_trimite_radar_video_si_progres():
    redis = FakeRedis()
    out = worker.run(
        "job_1", RadarScanJob(track=TRACK), redis, FakeSearcher(CANDIDATES), Classifier(client=None), now=NOW
    )
    assert [v.youtube_id for v in out] == ["vid1", "vid3"]
    assert out[0].id == worker.radar_id(TRACK.id, "vid1") and out[0].variant_type == "sped_up" and out[0].views == 1000
    assert out[1].views == 0
    state = parse_state(redis.hashes["job:job_1"])
    assert state["status"] == "done" and state["progress"] == 100
    assert state["result"]["kind"] == "radar" and len(state["result"]["data"]) == 2
    assert [e["progress"] for e in redis.published] == [5, 40, 60, 85, 90, 100]


def test_cota_terminata_apare_in_pasul_final():
    redis = FakeRedis()
    worker.run(
        "job_2", RadarScanJob(track=TRACK), redis, FakeSearcher(CANDIDATES[:1], ["karaoke"]), Classifier(client=None)
    )
    assert "karaoke" in parse_state(redis.hashes["job:job_2"])["step"]


def test_potrivirea_estimata_si_reurcarile(monkeypatch):
    monkeypatch.setenv("MULTIVERS_RADAR_REURCARI", "grupeaza")
    track = TRACK.model_copy(update={"duration_sec": 160.0})
    cands = [
        cand(1, "Noapte pe A2 sped up", 1000, "a"),
        cand(2, "noapte pe a2 (sped up)", 5000, "b"),
        cand(3, "Noapte pe A2 slowed + reverb", 300, "c"),
        cand(4, "Alta piesa sped up", 99, "d"),
    ]
    for c, sec in zip(cands, (128, 129, 200, 128)):
        c.duration_sec = sec
    out = worker.run("job_2", RadarScanJob(track=track), FakeRedis(), FakeSearcher(cands), Classifier(client=None))
    by_id = {v.youtube_id: v for v in out}
    assert set(by_id) == {"vid2", "vid3"}
    assert by_id["vid2"].match_pct == by_id["vid3"].match_pct == 69.0


def test_scan_raporteaza_eroarea(monkeypatch):
    redis = FakeRedis()
    fake = type("R", (), {"Redis": type("C", (), {"from_url": staticmethod(lambda url: redis)})})
    monkeypatch.setitem(__import__("sys").modules, "redis", fake)
    monkeypatch.setattr(worker, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("YouTube nu răspunde")))
    with pytest.raises(RuntimeError):
        worker.scan("job_2", RadarScanJob(track=TRACK).model_dump(mode="json"))
    state = parse_state(redis.hashes["job:job_2"])
    assert state["status"] == "failed" and "YouTube nu răspunde" in state["error"]


def test_fara_cheie_youtube_foloseste_rezultatele_salvate(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    redis = FakeRedis()
    out = worker.run("job_3", RadarScanJob(track=TRACK), redis)
    assert len(out) == 4 and all(v.track_id == TRACK.id for v in out)
    assert {v.variant_type for v in out} >= {"sped_up", "slowed_reverb", "bass_boost"}
    state = parse_state(redis.hashes["job:job_3"])
    assert state["status"] == "done" and len(state["result"]["data"]) == 4


def test_cota_terminata_trece_pe_rezultatele_salvate():
    searcher = FakeSearcher([], ["sped up", "slowed"])
    searcher.report.from_api.clear()
    out = worker.run("job_4", RadarScanJob(track=TRACK), FakeRedis(), searcher, Classifier(client=None))
    assert len(out) == 4


def test_youtube_cazut_fara_rezultate_salvate_e_eroare(tmp_path, monkeypatch):
    monkeypatch.setattr(worker, "FIXTURES", tmp_path)
    monkeypatch.setattr(worker, "saved", lambda track: None)

    class Broken:
        def search_track(self, title):
            raise worker.YouTubeError("Lipsește YOUTUBE_API_KEY.")

    with pytest.raises(worker.YouTubeError):
        worker.run("job_5", RadarScanJob(track=TRACK), FakeRedis(), Broken(), Classifier(client=None))


def test_rezultatele_salvate_respecta_contractul():
    for path in worker.FIXTURES.glob("*.json"):
        assert worker.saved(TRACK.model_copy(update={"id": path.stem}))


def test_piesa_incarcata_din_nou_gaseste_rezultatele_dupa_titlu(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    track = TRACK.model_copy(update={"id": "trk_nou123", "title": "NOAPTE pe A2"})
    out = worker.run("job_6", RadarScanJob(track=track), FakeRedis())
    old = worker.saved(TRACK.model_copy(update={"id": "trk_noapte"}))
    assert len(out) == len(old) > 0
    assert all(v.track_id == "trk_nou123" and v.id == worker.radar_id("trk_nou123", v.youtube_id) for v in out)


def test_titlu_necunoscut_fara_rezultate_salvate():
    assert worker.saved(TRACK.model_copy(update={"id": "trk_altul", "title": "Altă piesă"})) is None


def test_id_radar_depinde_de_piesa_si_video():
    a, b = worker.radar_id("trk_a", "vid1"), worker.radar_id("trk_b", "vid1")
    assert a != b and a == worker.radar_id("trk_a", "vid1") and a.startswith("rdr_") and len(a) == 20


def test_normalizarea_titlului():
    assert worker.norm("Neon pe Dâmbovița!") == "neon pe dambovita"


def test_sunetul_confirma_variantele(monkeypatch):
    track = TRACK.model_copy(update={"duration_sec": 160.0})
    cands = [cand(1, "Noapte pe A2 sped up", 1000, "a"), cand(3, "Noapte pe A2 slowed + reverb", 300, "c")]
    for c, sec in zip(cands, (128, 200)):
        c.duration_sec = sec
    seen = {}

    def fake_confirm(targets, master_key, **k):
        seen["targets"] = [(t.youtube_id, t.speed) for t in targets]
        seen["key"] = master_key
        return {"vid1": 98.0, "vid3": 5.0}

    monkeypatch.setattr(worker, "confirm", fake_confirm)
    redis = FakeRedis()
    out = worker.run("job_7", RadarScanJob(track=track), redis, FakeSearcher(cands), Classifier(client=None))
    # vid1 seamănă după sunet: 90-100 %; vid3 nu are nimic din piesă (5 %) și iese
    assert [(v.youtube_id, v.match_pct) for v in out] == [("vid1", 99.7)]
    assert seen["key"] == track.master_key
    assert seen["targets"] == [("vid1", 1.25), ("vid3", 0.8)]
    assert parse_state(redis.hashes["job:job_7"])["step"] == "Gata: 1 variante neoficiale, 1 confirmate după sunet, 1 scoase (altă înregistrare)"


def test_metadatele_perfecte_nu_tin_loc_de_sunet(monkeypatch):
    """100 % din metadate și 0 % după sunet dădea fix 30 %, cât pragul, și se număra „confirmat după sunet”.

    Acum: ce nu are nimic din piesă iese; ce seamănă puțin rămâne, cu scor mic, și nu se numără confirmat."""
    track = TRACK.model_copy(update={"duration_sec": 160.0})
    cands = [cand(1, "Noapte pe A2 sped up", 1000, "a"), cand(3, "Noapte pe A2 slowed + reverb", 300, "c")]
    for c, sec in zip(cands, (128, 200)):
        c.duration_sec = sec
    monkeypatch.setattr(worker, "estimate_pct", lambda *a, **k: 100.0)
    monkeypatch.setattr(worker, "confirm", lambda targets, key, **k: {"vid1": 0.0, "vid3": 39.9})
    redis = FakeRedis()
    out = worker.run("job_8", RadarScanJob(track=track), redis, FakeSearcher(cands), Classifier(client=None))
    assert {v.youtube_id: v.match_pct for v in out} == {"vid3": 57.9}
    assert "confirmate după sunet" not in parse_state(redis.hashes["job:job_8"])["step"]


def test_confirmate_dupa_sunet_numara_doar_ce_seamana(monkeypatch):
    track = TRACK.model_copy(update={"duration_sec": 160.0})
    cands = [cand(1, "Noapte pe A2 sped up", 1000, "a"), cand(3, "Noapte pe A2 slowed + reverb", 300, "c")]
    for c, sec in zip(cands, (128, 200)):
        c.duration_sec = sec
    monkeypatch.setattr(worker, "estimate_pct", lambda *a, **k: 80.0)
    monkeypatch.setattr(worker, "confirm", lambda targets, key, **k: {"vid1": 50.0})  # vid3 nu s-a putut asculta
    redis = FakeRedis()
    out = worker.run("job_9", RadarScanJob(track=track), redis, FakeSearcher(cands), Classifier(client=None))
    assert {v.youtube_id: v.match_pct for v in out} == {"vid1": 91.7, "vid3": 80.0}
    assert "2 variante neoficiale, 1 confirmate după sunet" in parse_state(redis.hashes["job:job_9"])["step"]


def test_canalul_artistului_nu_e_varianta_neoficiala():
    assert worker.own_channel("Minelli", "Minelli")
    assert worker.own_channel("Minelli - Topic", "Minelli")
    assert worker.own_channel("MinelliVEVO", "Minelli")
    assert worker.own_channel("Carla's Dreams", "Carla’s Dreams")
    assert not worker.own_channel("Nightcore Minelli Fan", "Minelli")
    assert not worker.own_channel("chouko", "Minelli")
    assert not worker.own_channel(None, "Minelli")




def test_implicit_fiecare_incarcare_ramane_in_radar(monkeypatch):
    monkeypatch.delenv("MULTIVERS_RADAR_REURCARI", raising=False)
    track = TRACK.model_copy(update={"duration_sec": 160.0})
    cands = [cand(1, "Noapte pe A2 sped up", 1000, "a"), cand(2, "noapte pe a2 (sped up)", 5000, "b")]
    for c in cands:
        c.duration_sec = 128
    out = worker.run("job_3", RadarScanJob(track=track), FakeRedis(), FakeSearcher(cands), Classifier(client=None))
    assert {v.youtube_id for v in out} == {"vid1", "vid2"}


def test_al_doilea_ascultator_confirma_si_scoate(tmp_path, monkeypatch):
    monkeypatch.setattr(worker, "VERDICTS_DIR", tmp_path)
    (tmp_path / f"{TRACK.id}.json").write_text(
        '{"vid1": {"same": true, "type": "slowed_reverb", "by": "astra"}, "vid3": {"same": false}, "vid9": {"same": null}}',
        encoding="utf-8")
    out = worker.run("job_4", RadarScanJob(track=TRACK), FakeRedis(), FakeSearcher(CANDIDATES), Classifier(client=None))
    assert [v.youtube_id for v in out] == ["vid1"]  # vid3: altă înregistrare, spune ascultătorul
    assert out[0].audio_judge == "listener" and out[0].match_pct >= 90 and out[0].variant_type == "slowed_reverb"


def test_fara_verdicte_nimic_nu_se_schimba(tmp_path, monkeypatch):
    monkeypatch.setattr(worker, "VERDICTS_DIR", tmp_path)
    (tmp_path / f"{TRACK.id}.json").write_text("nu e json", encoding="utf-8")
    out = worker.run("job_5", RadarScanJob(track=TRACK), FakeRedis(), FakeSearcher(CANDIDATES), Classifier(client=None))
    assert [v.youtube_id for v in out] == ["vid1", "vid3"] and all(v.audio_judge is None for v in out)


def test_viteza_si_inaltimea_ajung_in_dovada(monkeypatch):
    from multivers_radar.audio import Heard

    cands = [cand(1, "Noapte pe A2 sped up", 1000, "a"), cand(3, "Noapte pe A2 slowed + reverb", 300, "c")]
    monkeypatch.setattr(worker, "confirm", lambda targets, key, **k: {"vid1": Heard.of(80.0, {"pitch": 1.06, "tempo": 1.25})})
    out = {v.youtube_id: v for v in worker.run("job_s", RadarScanJob(track=TRACK), FakeRedis(), FakeSearcher(cands), Classifier(client=None))}
    assert (out["vid1"].audio_speed, out["vid1"].audio_pitch) == (1.25, 1.06)
    assert (out["vid3"].audio_speed, out["vid3"].audio_pitch) == (None, None)
