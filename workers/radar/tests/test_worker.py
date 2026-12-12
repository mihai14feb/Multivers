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
    assert out[0].id == "rdr_vid1" and out[0].variant_type == "sped_up" and out[0].views == 1000
    assert out[1].views == 0
    state = parse_state(redis.hashes["job:job_1"])
    assert state["status"] == "done" and state["progress"] == 100
    assert state["result"]["kind"] == "radar" and len(state["result"]["data"]) == 2
    assert [e["progress"] for e in redis.published] == [5, 40, 100]


def test_cota_terminata_apare_in_pasul_final():
    redis = FakeRedis()
    worker.run(
        "job_2", RadarScanJob(track=TRACK), redis, FakeSearcher(CANDIDATES[:1], ["karaoke"]), Classifier(client=None)
    )
    assert "karaoke" in parse_state(redis.hashes["job:job_2"])["step"]


def test_cu_audio_calculeaza_potrivirea_si_scoate_reurcarile(monkeypatch, tmp_path):
    monkeypatch.setattr(worker, "match_pct", lambda ref, path: (97.0 if "vid1" in str(path) else 88.0, 1.0))
    monkeypatch.setattr(worker, "fingerprint", lambda path, *a: [1, 2, 3] if "vid4" not in str(path) else [9, 9, 9])
    monkeypatch.setattr(worker, "dedupe", lambda fps, views: {"vid1": ["vid3"], "vid4": []})
    cands = CANDIDATES + [cand(4, "noapte pe a2 karaoke", 20)]
    out = worker.run(
        "job_2",
        RadarScanJob(track=TRACK),
        FakeRedis(),
        FakeSearcher(cands),
        Classifier(client=None),
        reference=[1, 2, 3],
        audio_for=lambda vid: tmp_path / f"{vid}.m4a",
    )
    assert {v.youtube_id: v.match_pct for v in out} == {"vid1": 97.0, "vid4": 88.0}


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
    monkeypatch.setattr(worker, "saved", lambda track_id: None)

    class Broken:
        def search_track(self, title):
            raise worker.YouTubeError("Lipsește YOUTUBE_API_KEY.")

    with pytest.raises(worker.YouTubeError):
        worker.run("job_5", RadarScanJob(track=TRACK), FakeRedis(), Broken(), Classifier(client=None))


def test_rezultatele_salvate_respecta_contractul():
    for path in worker.FIXTURES.glob("*.json"):
        assert worker.saved(path.stem)
