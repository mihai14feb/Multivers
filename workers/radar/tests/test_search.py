import io
import json
import urllib.error
from datetime import UTC, datetime
from pathlib import Path

import pytest

from multivers_radar import search
from multivers_radar.search import Cache, QuotaExceeded, Searcher, YouTubeError

SAVED = Path(__file__).parent / "youtube"
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC).timestamp()


def saved(name: str) -> dict:
    return json.loads((SAVED / f"{name}.json").read_text(encoding="utf-8"))


class FakeYouTube:
    def __init__(self, quota_error_on: str | None = None):
        self.calls: list[tuple[str, dict]] = []
        self.quota_error_on = quota_error_on

    def __call__(self, endpoint: str, params: dict) -> dict:
        self.calls.append((endpoint, params))
        if endpoint == self.quota_error_on:
            raise QuotaExceeded("cota")
        if endpoint == "search":
            name = "search_nightcore" if params["q"].endswith("nightcore") else "search_sped_up"
            return saved(name)
        return saved(endpoint)

    def count(self, endpoint: str) -> int:
        return sum(1 for e, _ in self.calls if e == endpoint)


class Clock:
    def __init__(self, t: float = NOW):
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def yt():
    return FakeYouTube()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def searcher(yt, clock):
    return Searcher(Cache(":memory:"), fetch=yt, clock=clock)


def test_build_query_curata_spatiile():
    assert search.build_query("  Noapte   pe A2 ", "sped up") == "Noapte pe A2 sped up"


def test_sufixele_cerute():
    assert search.SUFFIXES == ("sped up", "slowed", "reverb", "nightcore", "bass boosted", "8d", "karaoke")


def test_ziua_de_cota_e_ora_pacificului():

    assert search.quota_day(datetime(2026, 12, 12, 7, 0, tzinfo=UTC)) == "2026-12-11"
    assert search.quota_day(datetime(2026, 12, 12, 9, 0, tzinfo=UTC)) == "2026-12-12"


def test_parse_search_sare_canalele_si_decodeaza_html():
    videos = search.parse_search(saved("search_sped_up"))
    assert [v["youtube_id"] for v in videos] == ["aaaaaaaaaa1", "aaaaaaaaaa2"]
    assert videos[0]["title"] == "Noapte pe A2 (sped up) & reverb – tiktok version"
    assert videos[1]["title"] == "Noapte pe A2 'nightcore'"


def test_abonati_ascunsi_sunt_none():
    assert search.parse_channels(saved("channels")) == {
        "UCfastvibes": {"subscribers": 182000},
        "UCnightcore": {"subscribers": None},
    }


def test_parse_duration():
    assert search.parse_duration("PT2M8S") == 128
    assert search.parse_duration("PT1H0M0S") == 3600
    assert search.parse_duration("P1DT1S") == 86401
    assert search.parse_duration("P0D") is None
    assert search.parse_duration(None) is None


def test_parse_videos_aduce_durata_taguri_categorie():
    v = search.parse_videos(saved("videos"))["aaaaaaaaaa1"]
    assert v["views"] == 1284302 and v["duration_sec"] == 128 and v["category_id"] == "10"
    assert "artist demo" in v["tags"] and "spotify" in v["description"]


def test_merge_deduplica_si_pastreaza_sufixele():
    merged = search.merge(
        {
            "sped up": search.parse_search(saved("search_sped_up")),
            "nightcore": search.parse_search(saved("search_nightcore")),
        }
    )
    by_id = {c.youtube_id: c for c in merged}
    assert len(merged) == 2
    assert by_id["aaaaaaaaaa2"].suffixes == ["sped up", "nightcore"]
    assert by_id["aaaaaaaaaa1"].url == "https://www.youtube.com/watch?v=aaaaaaaaaa1"


def test_chunks_cate_50():
    assert [len(c) for c in search.chunks([str(i) for i in range(120)])] == [50, 50, 20]


def test_cautarea_completa_aduce_vizualizari_si_abonati(searcher, yt):
    report = searcher.search_track("Noapte pe A2")
    assert report.complete
    assert report.from_api == list(search.SUFFIXES)
    assert yt.count("search") == 7
    by_id = {c.youtube_id: c for c in report.candidates}
    assert by_id["aaaaaaaaaa1"].views == 1284302
    assert by_id["aaaaaaaaaa1"].channel_subscribers == 182000
    assert by_id["aaaaaaaaaa2"].channel_subscribers is None

    assert searcher.cache.used("2026-12-12") == 702


def test_a_doua_oara_nu_mai_cheama_youtube(searcher, yt):
    searcher.search_track("Noapte pe A2")
    yt.calls.clear()
    report = searcher.search_track("noapte pe a2")
    assert yt.calls == []
    assert report.from_cache == list(search.SUFFIXES)
    assert len(report.candidates) == 2


def test_memoria_rezista_dupa_repornire(tmp_path, yt, clock):
    path = tmp_path / "cache.sqlite"
    Searcher(Cache(path), fetch=yt, clock=clock).search_track("Noapte pe A2")
    yt.calls.clear()
    again = Searcher(Cache(path), fetch=yt, clock=clock)
    again.search_track("Noapte pe A2")
    assert yt.calls == []
    assert again.cache.used("2026-12-12") == 702


def test_cautarea_expira_dupa_o_saptamana(searcher, yt, clock):
    searcher.search("Noapte pe A2", "slowed")
    clock.t += search.SEARCH_TTL_SEC + 1
    _, cached = searcher.search("Noapte pe A2", "slowed")
    assert not cached
    assert yt.count("search") == 2


def test_vizualizarile_se_reimprospateaza_zilnic(searcher, yt, clock):
    searcher.search_track("Noapte pe A2", suffixes=["sped up"])
    clock.t += search.STATS_TTL_SEC + 1
    searcher.search_track("Noapte pe A2", suffixes=["sped up"])
    assert yt.count("search") == 1
    assert yt.count("videos") == 2


def test_sare_ce_nu_incape_in_cota(yt, clock):
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, daily_units=350)
    report = s.search_track("Noapte pe A2")
    assert report.from_api == ["sped up", "slowed", "reverb"]
    assert report.skipped == ["nightcore", "bass boosted", "8d", "karaoke"]
    assert not report.complete
    assert yt.count("search") == 3
    assert s.remaining_searches() == 0


def test_cota_se_reface_a_doua_zi(yt, clock):
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, daily_units=100)
    s.search("Noapte pe A2", "slowed")
    with pytest.raises(QuotaExceeded):
        s.search("Noapte pe A2", "karaoke")
    clock.t += 24 * 3600
    assert s.remaining_searches() == 1


def test_cand_youtube_zice_cota_ziua_se_inchide(clock):
    yt = FakeYouTube(quota_error_on="search")
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock)
    report = s.search_track("Noapte pe A2")
    assert report.skipped == list(search.SUFFIXES)
    assert yt.count("search") == 1
    assert s.remaining_units() == 0


def test_cota_terminata_la_statistici_pastreaza_cautarile(clock):
    yt = FakeYouTube(quota_error_on="videos")
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock)
    report = s.search_track("Noapte pe A2", suffixes=["sped up"])
    assert [c.views for c in report.candidates] == [None, None]
    assert report.from_api == ["sped up"]


def test_refresh_ocoleste_memoria(searcher, yt):
    searcher.search("Noapte pe A2", "8d")
    searcher.search("Noapte pe A2", "8d", refresh=True)
    assert yt.count("search") == 2


def test_fara_cheie_eroare_clara(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    with pytest.raises(YouTubeError, match="YOUTUBE_API_KEY"):
        search.http_fetch("search", {"q": "x"})


def test_403_quota_devine_quota_exceeded(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "test")
    body = io.BytesIO(json.dumps(saved("quota_exceeded")).encode())

    def refuse(url, timeout):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, body)

    monkeypatch.setattr(search.urllib.request, "urlopen", refuse)
    with pytest.raises(QuotaExceeded):
        search.http_fetch("search", {"q": "x"})


def test_memoria_sta_in_radacina_repo_ului(monkeypatch, tmp_path):
    (tmp_path / "AGENTS.md").write_text("x")
    (tmp_path / "workers" / "radar").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "workers" / "radar")
    cache = Cache()
    assert (tmp_path / "data" / "radar" / "youtube_cache.sqlite").exists()
    cache.db.close()


class PagedYouTube:
    """Dă câte o pagină cu id-uri unice pe interogare și pagină; prima pagină are nextPageToken."""

    def __init__(self):
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, endpoint: str, params: dict) -> dict:
        self.calls.append((endpoint, dict(params)))
        if endpoint == "search":
            page = 2 if params.get("pageToken") else 1
            q = params["q"]
            items = [{"id": {"videoId": f"{abs(hash((q, page, i))) % 10**11:011d}"},
                      "snippet": {"title": f"{q} {i}", "description": "", "channelTitle": f"canal {i}", "channelId": f"UC{i}",
                                  "publishedAt": ""}} for i in range(3)]
            return {"items": items, **({"nextPageToken": "p2"} if page == 1 else {})}
        return {"items": []}


def test_cautarea_adanca_cauta_si_cu_artistul_si_pe_doua_pagini(clock):
    yt = PagedYouTube()
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock)
    report = s.search_deep("Rampampam", "Minelli")
    queries = [p["q"] for e, p in yt.calls if e == "search"]
    assert "Minelli Rampampam sped up" in queries and "Rampampam lyrics" in queries
    assert queries.count("Rampampam sped up") == 2  # două pagini
    assert all(p["maxResults"] == "50" for e, p in yt.calls if e == "search")
    assert len(queries) == sum(pages for _, _, pages in search.DEEP_QUERIES)
    assert len(report.candidates) == 3 * len(queries)
    # a doua oară totul vine din memorie, fără cotă
    yt.calls.clear()
    again = s.search_deep("Rampampam", "Minelli")
    assert [e for e, _ in yt.calls if e == "search"] == [] and not again.from_api


def test_cautarea_adanca_se_opreste_cand_se_termina_cota(clock):
    yt = PagedYouTube()
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, daily_units=500)
    report = s.search_deep("Rampampam", "Minelli")
    assert len(report.from_api) == 5 and report.skipped
