import hashlib
import io
import json
import subprocess
import sys
import threading
import urllib.error
from datetime import UTC, datetime
from pathlib import Path

import pytest

from multivers_radar import search
from multivers_radar.search import Cache, QuotaExceeded, Searcher, SearchReport, YouTubeError

SAVED = Path(__file__).parent / "youtube"
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC).timestamp()
RUN_YTDLP = search.run_ytdlp  # cel adevărat; în teste e înlocuit de `fara_yt_dlp_adevarat`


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


@pytest.fixture(autouse=True)
def fara_yt_dlp_adevarat(monkeypatch):
    """Niciun test nu pornește yt-dlp adevărat (ar căuta pe YouTube): căutările lui trec doar prin funcții false."""
    started: list[list[str]] = []

    def refuse(cmd, timeout):
        started.append(cmd)
        raise RuntimeError("testele nu pornesc yt-dlp")

    monkeypatch.setattr(search, "run_ytdlp", refuse)
    yield
    assert started == [], "un test a încercat să pornească yt-dlp adevărat"


@pytest.fixture
def yt():
    return FakeYouTube()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def searcher(yt, clock):
    return Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=False)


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
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=False)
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
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, daily_units=500, ytdlp=False)
    report = s.search_deep("Rampampam", "Minelli")
    assert len(report.from_api) == 5 and report.skipped


# --- căutarea fără cotă, prin yt-dlp ---


def ytdlp_entry(video_id: str, title: str = "Rampampam (sped up)", **extra) -> dict:
    """O intrare din `entries`, cum o scrie `yt-dlp --flat-playlist --dump-single-json`."""
    return {"id": video_id, "title": title, "description": None, "channel": "Fast Vibes", "channel_id": "UCfastvibes",
            "uploader": "Fast Vibes", "view_count": 1200, "duration": 95, "live_status": None, **extra}


def ytdlp_id(query: str, i: int) -> str:
    return "y" + hashlib.md5(f"{query}|{i}".encode()).hexdigest()[:10]


def paged_id(query: str, page: int, i: int) -> str:
    """Id-ul pe care îl dă PagedYouTube pentru interogarea, pagina și poziția date."""
    return f"{abs(hash((query, page, i))) % 10**11:011d}"


class FakeYtdlp:
    """Căutare yt-dlp falsă: trei videouri cu id-uri unice pe interogare; ține minte apelurile și firul lor."""

    def __init__(self, fail: tuple[str, ...] = (), extra: dict[str, list[dict]] | None = None):
        self.calls: list[tuple[str, int]] = []
        self.threads: set[int] = set()
        self.fail = set(fail)
        self.extra = extra or {}

    def __call__(self, query: str, limit: int) -> list[dict] | None:
        self.calls.append((query, limit))
        self.threads.add(threading.get_ident())
        if query in self.fail:
            return None
        entries = [ytdlp_entry(ytdlp_id(query, i), f"{query} {i}", view_count=1000 + i, duration=90 + i) for i in range(3)]
        return search.parse_ytdlp({"entries": entries + self.extra.get(query, [])})

    def queries(self) -> list[str]:
        return [q for q, _ in self.calls]


ALL_YTDLP = 2 * len(search.YTDLP_SUFFIXES)  # fiecare sufix, cu titlul și cu „artist titlu”


def test_sufixele_yt_dlp_cerute():
    asked = {"", "sped up", "speed up", "sped up tiktok", "nightcore", "slowed", "slowed reverb", "slowed + reverb",
             "reverb", "bass boosted", "bass boost", "8d audio", "karaoke", "instrumental", "acapella", "vocals only",
             "lyrics", "tiktok", "tiktok version", "daycore", "1 hour", "loop", "mashup", "ускоренная", "замедленная",
             "speed up версия", "hızlandırılmış", "yavaşlatılmış", "acelerado", "lento"}
    assert set(search.YTDLP_SUFFIXES) == asked
    assert len(search.YTDLP_SUFFIXES) == len(asked)  # fără dubluri


def test_interogarile_yt_dlp_cu_titlul_si_cu_artistul():
    queries = search.ytdlp_queries("  Rampampam ", " Minelli ")
    assert len(queries) == ALL_YTDLP
    assert queries[0] == ("titlu", "Rampampam") and ("artist", "Minelli Rampampam") in queries
    assert ("sped up", "Rampampam sped up") in queries and ("sped up", "Minelli Rampampam sped up") in queries
    assert ("ускоренная", "Minelli Rampampam ускоренная") in queries
    assert search.ytdlp_queries("Rampampam", "") == [q for q in queries if not q[1].startswith("Minelli")]
    assert search.ytdlp_queries("  ", "Minelli") == []


def test_parse_ytdlp_da_forma_de_la_parse_search_plus_vizualizari_si_durata():
    videos = search.parse_ytdlp({"entries": [ytdlp_entry("aaaaaaaaaa1", description="spedup #tiktok")]})
    assert videos == [
        {"youtube_id": "aaaaaaaaaa1", "title": "Rampampam (sped up)", "description": "spedup #tiktok",
         "channel": "Fast Vibes", "channel_id": "UCfastvibes", "published_at": "", "views": 1200, "duration_sec": 95.0}
    ]
    assert set(videos[0]) == set(search.parse_search(saved("search_sped_up"))[0]) | {"views", "duration_sec"}
    assert isinstance(videos[0]["views"], int) and isinstance(videos[0]["duration_sec"], float)
    (c,) = search.merge({"sped up": videos})
    assert c.views == 1200 and c.duration_sec == 95.0 and c.url.endswith("aaaaaaaaaa1")


def test_parse_ytdlp_fara_valori_pune_none_si_text_gol():
    entry = ytdlp_entry("a-_aaaaaaa1", description=None, channel=None, channel_id=None, view_count=None, duration=None)
    (v,) = search.parse_ytdlp({"entries": [entry]})
    assert v["description"] == "" and v["channel"] == "Fast Vibes" and v["channel_id"] == ""  # canalul din `uploader`
    assert v["views"] is None and v["duration_sec"] is None
    (zero,) = search.parse_ytdlp({"entries": [ytdlp_entry("aaaaaaaaaa1", view_count=0, duration=0)]})
    assert zero["views"] == 0 and zero["duration_sec"] is None


def test_parse_ytdlp_sare_transmisiunile_si_intrarile_stricate():
    entries = [
        ytdlp_entry("aaaaaaaaaa1", live_status="is_live"),
        ytdlp_entry("aaaaaaaaaa2", live_status="is_upcoming"),
        ytdlp_entry("aaaaaaaaaa3", live_status="was_live"),
        ytdlp_entry(""),
        ytdlp_entry("scurt"),
        ytdlp_entry("UCfastvibes0000000000000"),  # un canal, nu un video
        ytdlp_entry("aaaaaaaaaa4", title=""),
        ytdlp_entry("aaaaaaaaaa5", title="   "),
        ytdlp_entry("aaaaaaaaaa6", title=None),
        {"title": "fără id"},
        None,
        ytdlp_entry("aaaaaaaaaa7"),
    ]
    assert [v["youtube_id"] for v in search.parse_ytdlp({"entries": entries})] == ["aaaaaaaaaa3", "aaaaaaaaaa7"]


def test_parse_ytdlp_fara_rezultate_e_lista_goala():
    assert search.parse_ytdlp({}) == [] and search.parse_ytdlp({"entries": None}) == []


def test_ytdlp_command_e_comanda_din_audio(monkeypatch):
    monkeypatch.setattr("multivers_radar.audio.ytdlp_cmd", lambda: ["yt-dlp", "--js-runtimes", "node"])
    assert search.ytdlp_command() == ["yt-dlp", "--js-runtimes", "node"]
    monkeypatch.setattr("multivers_radar.audio.ytdlp_cmd", lambda: None)
    assert search.ytdlp_command() is None


def test_ytdlp_command_da_none_cand_audio_nu_se_poate_folosi(monkeypatch):
    def broken():
        raise ImportError("fără numpy")

    monkeypatch.setattr("multivers_radar.audio.ytdlp_cmd", broken)
    assert search.ytdlp_command() is None


def test_ytdlp_search_construieste_comanda(monkeypatch):
    monkeypatch.setattr(search, "ytdlp_command", lambda: ["yt-dlp", "--js-runtimes", "node"])
    seen = []

    def run(cmd, timeout):
        seen.append((cmd, timeout))
        return json.dumps({"entries": [ytdlp_entry("aaaaaaaaaa1"), ytdlp_entry("aaaaaaaaaa2", live_status="is_live")]})

    videos = search.ytdlp_search("  Rampampam   sped up ", limit=100, run=run, timeout=42)
    assert [v["youtube_id"] for v in videos] == ["aaaaaaaaaa1"]
    assert seen == [(["yt-dlp", "--js-runtimes", "node", "ytsearch100:Rampampam sped up", "--flat-playlist",
                      "--dump-single-json", "--no-warnings", "--skip-download"], 42)]
    search.ytdlp_search("Rampampam", run=run)
    assert seen[-1][0][3] == f"ytsearch{search.YTDLP_RESULTS}:Rampampam" and seen[-1][1] == 180


def test_ytdlp_search_fara_rezultate_e_lista_goala_nu_none(monkeypatch):
    monkeypatch.setattr(search, "ytdlp_command", lambda: ["yt-dlp"])
    assert search.ytdlp_search("Rampampam", run=lambda cmd, timeout: '{"entries": []}') == []


@pytest.mark.parametrize(
    "error",
    [subprocess.TimeoutExpired("yt-dlp", 180), subprocess.CalledProcessError(1, "yt-dlp", stderr="ERROR: 429\n"),
     FileNotFoundError("yt-dlp"), RuntimeError("altceva")],
)
def test_ytdlp_search_da_none_cand_yt_dlp_cade(monkeypatch, error):
    monkeypatch.setattr(search, "ytdlp_command", lambda: ["yt-dlp"])

    def run(cmd, timeout):
        raise error

    assert search.ytdlp_search("Rampampam", run=run) is None


@pytest.mark.parametrize("stdout", ["", "ERROR: nu e JSON", '{"entries": [', "null", "[]"])
def test_ytdlp_search_da_none_la_json_stricat(monkeypatch, stdout):
    monkeypatch.setattr(search, "ytdlp_command", lambda: ["yt-dlp"])
    assert search.ytdlp_search("Rampampam", run=lambda cmd, timeout: stdout) is None


def test_ytdlp_search_fara_yt_dlp_da_none_fara_sa_porneasca_nimic(monkeypatch):
    monkeypatch.setattr(search, "ytdlp_command", lambda: None)
    started = []
    assert search.ytdlp_search("Rampampam", run=lambda cmd, timeout: started.append(cmd)) is None
    assert started == []


def test_run_ytdlp_da_iesirea_si_ridica_la_cod_de_eroare():
    assert json.loads(RUN_YTDLP([sys.executable, "-c", "print('{\"entries\": []}')"], 30)) == {"entries": []}
    with pytest.raises(subprocess.CalledProcessError):
        RUN_YTDLP([sys.executable, "-c", "import sys; sys.exit(3)"], 30)
    with pytest.raises(subprocess.TimeoutExpired):
        RUN_YTDLP([sys.executable, "-c", "import time; time.sleep(30)"], 0.2)


def test_ytdlp_search_da_none_cand_comanda_iese_cu_eroare(monkeypatch):
    monkeypatch.setattr(search, "ytdlp_command", lambda: [sys.executable, "-c", "import sys; sys.exit('ERROR: 429')"])
    assert search.ytdlp_search("Rampampam", run=RUN_YTDLP, timeout=30) is None


def test_searcher_alege_singur_cautarea_yt_dlp(monkeypatch, yt, clock):
    def make(**kw):
        return Searcher(Cache(":memory:"), fetch=yt, clock=clock, **kw)

    fake = FakeYtdlp()
    monkeypatch.delenv("MULTIVERS_RADAR_YTDLP", raising=False)
    monkeypatch.setattr(search, "ytdlp_command", lambda: ["yt-dlp"])
    assert make().ytdlp is search.ytdlp_search
    assert make(ytdlp=False).ytdlp is None
    assert make(ytdlp=fake).ytdlp is fake
    monkeypatch.setenv("MULTIVERS_RADAR_YTDLP", "0")
    assert make().ytdlp is None
    assert make(ytdlp=fake).ytdlp is fake  # cea primită explicit rămâne
    monkeypatch.delenv("MULTIVERS_RADAR_YTDLP")
    monkeypatch.setattr(search, "ytdlp_command", lambda: None)
    assert make().ytdlp is None


def test_raportul_vechi_cu_patru_campuri_merge_in_continuare():
    report = SearchReport([], ["a"], ["b"], ["c"])
    assert (report.from_cache, report.from_api, report.skipped, report.from_ytdlp) == (["a"], ["b"], ["c"], [])
    assert SearchReport([], [], [], []).complete


def test_merge_completeaza_ce_lipsea_din_a_doua_sursa():
    api = {"youtube_id": "aaaaaaaaaa1", "title": "din API", "description": "", "channel": "Fast Vibes",
           "channel_id": "UCfastvibes", "published_at": "2026-01-01T00:00:00Z"}
    ytdlp = search.parse_ytdlp({"entries": [ytdlp_entry("aaaaaaaaaa1", description="din yt-dlp")]})
    (c,) = search.merge({"sped up": [api], "nightcore": ytdlp})
    assert c.title == "din API" and c.published_at == "2026-01-01T00:00:00Z"  # ce exista rămâne
    assert c.views == 1200 and c.duration_sec == 95.0 and c.description == "din yt-dlp"
    assert c.suffixes == ["sped up", "nightcore"]


def test_cautarea_yt_dlp_grupeaza_pe_sufix_si_spune_ce_a_cerut(clock, yt):
    fake = FakeYtdlp()
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake)
    results, from_cache, fetched = s.search_ytdlp("Rampampam", "Minelli")
    assert set(results) == {s or "titlu" for s in search.YTDLP_SUFFIXES} | {"artist"}
    assert [v["youtube_id"] for v in results["sped up"]] == [
        ytdlp_id(q, i) for q in ("Rampampam sped up", "Minelli Rampampam sped up") for i in range(3)
    ]
    assert from_cache == [] and fetched == [q for _, q in search.ytdlp_queries("Rampampam", "Minelli")]
    assert sorted(fake.calls) == sorted((q, search.YTDLP_RESULTS) for q in fetched)
    assert yt.calls == []  # fără niciun apel la API, deci fără cotă


def test_cautarea_yt_dlp_fara_artist_cauta_doar_titlul(clock, yt):
    fake = FakeYtdlp()
    results, _, fetched = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake).search_ytdlp("Rampampam", "")
    assert len(fetched) == len(search.YTDLP_SUFFIXES) and "artist" not in results


def test_yt_dlp_ruleaza_pe_alte_fire_iar_memoria_doar_pe_firul_apelantului(clock, yt):
    class WatchedCache(Cache):
        threads: set[int] = set()

        def get(self, key, ttl_sec, now):
            self.threads.add(threading.get_ident())
            return super().get(key, ttl_sec, now)

        def put(self, key, body, now):
            self.threads.add(threading.get_ident())
            super().put(key, body, now)

    fake = FakeYtdlp()
    cache = WatchedCache(":memory:")
    Searcher(cache, fetch=yt, clock=clock, ytdlp=fake).search_ytdlp("Rampampam", "Minelli")
    assert cache.threads == {threading.get_ident()}
    assert fake.threads and threading.get_ident() not in fake.threads


def test_a_doua_cautare_yt_dlp_vine_din_memorie(clock, yt):
    fake = FakeYtdlp()
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake)
    first, _, fetched = s.search_ytdlp("Rampampam", "Minelli")
    fake.calls.clear()
    again, from_cache, fetched_again = s.search_ytdlp("rampampam", "MINELLI")
    assert fake.calls == [] and fetched_again == []
    assert [q.casefold() for q in from_cache] == [q.casefold() for q in fetched]
    assert again == first


def test_cautarea_yt_dlp_expira_dupa_o_saptamana_si_refresh_ocoleste_memoria(clock, yt):
    fake = FakeYtdlp()
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake)
    s.search_ytdlp("Rampampam")
    s.search_ytdlp("Rampampam", refresh=True)
    assert len(fake.calls) == 2 * len(search.YTDLP_SUFFIXES)
    clock.t += search.SEARCH_TTL_SEC + 1
    _, from_cache, fetched = s.search_ytdlp("Rampampam")
    assert from_cache == [] and len(fetched) == len(search.YTDLP_SUFFIXES)


def test_cautarea_yt_dlp_esuata_nu_se_salveaza_iar_cea_goala_da(clock, yt):
    fake = FakeYtdlp(fail=("Rampampam slowed",), extra={})
    empty = "Rampampam loop"
    original = fake.__call__
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=lambda q, n: [] if q == empty and fake.calls.append((q, n)) is None else original(q, n))
    results, _, fetched = s.search_ytdlp("Rampampam")
    assert "slowed" not in results and "Rampampam slowed" not in fetched
    assert results["loop"] == [] and empty in fetched
    assert len(fetched) == len(search.YTDLP_SUFFIXES) - 1  # un eșec nu oprește celelalte căutări

    fake.calls.clear()
    fake.fail.clear()
    results, from_cache, fetched = s.search_ytdlp("Rampampam")
    assert fake.queries() == ["Rampampam slowed"]  # doar cea eșuată e reîncercată
    assert fetched == ["Rampampam slowed"] and len(from_cache) == len(search.YTDLP_SUFFIXES) - 1
    assert len(results["slowed"]) == 3


def test_cautarea_yt_dlp_care_ridica_e_tratata_ca_esuata(clock, yt):
    fake = FakeYtdlp()

    def flaky(query, limit):
        if query == "Rampampam karaoke":
            raise RuntimeError("yt-dlp a murit")
        return fake(query, limit)

    results, _, fetched = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=flaky).search_ytdlp("Rampampam")
    assert "karaoke" not in results and len(fetched) == len(search.YTDLP_SUFFIXES) - 1


def test_dupa_esecuri_la_rand_nu_mai_porneste_alte_cautari(monkeypatch, clock, yt):
    monkeypatch.setenv("MULTIVERS_RADAR_YTDLP_FIRE", "1")
    fake = FakeYtdlp(fail=tuple(q for _, q in search.ytdlp_queries("Rampampam", "Minelli")))
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake)
    assert s.search_ytdlp("Rampampam", "Minelli") == ({}, [], [])
    assert len(fake.calls) == search.YTDLP_MAX_FAILURES
    # nimic nu s-a salvat: când yt-dlp își revine, toate se cer din nou
    fake.fail.clear()
    fake.calls.clear()
    assert len(s.search_ytdlp("Rampampam", "Minelli")[2]) == ALL_YTDLP


def test_esecuri_rare_nu_opresc_cautarile(monkeypatch, clock, yt):
    monkeypatch.setenv("MULTIVERS_RADAR_YTDLP_FIRE", "1")
    queries = [q for _, q in search.ytdlp_queries("Rampampam")]
    fake = FakeYtdlp(fail=tuple(queries[::2]))  # fiecare a doua eșuează, dar niciodată patru la rând
    _, _, fetched = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake).search_ytdlp("Rampampam")
    assert fetched == queries[1::2] and len(fake.calls) == len(queries)


def test_cautarea_adanca_uneste_api_cu_yt_dlp_si_deduplica(clock):
    yt = PagedYouTube()
    shared = paged_id("Rampampam sped up", 1, 0)  # același video îl găsește și yt-dlp, la „nightcore”
    fake = FakeYtdlp(extra={"Rampampam nightcore": [ytdlp_entry(shared, view_count=777, duration=91)]})
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake)
    report = s.search_deep("Rampampam", "Minelli")

    api_queries = sum(pages for _, _, pages in search.DEEP_QUERIES)
    assert len(report.from_api) == api_queries and report.complete
    assert sorted(report.from_ytdlp) == sorted(q for _, q in search.ytdlp_queries("Rampampam", "Minelli"))
    by_id = {c.youtube_id: c for c in report.candidates}
    assert len(report.candidates) == len(by_id) == 3 * api_queries + 3 * ALL_YTDLP
    assert by_id[shared].suffixes == ["sped up", "nightcore"]
    assert by_id[shared].title == "Rampampam sped up 0"  # rămâne ce a venit din API
    assert by_id[shared].views == 777 and by_id[shared].duration_sec == 91.0  # API-ul n-a avut statistici
    only_ytdlp = by_id[ytdlp_id("Minelli Rampampam ускоренная", 2)]
    assert only_ytdlp.suffixes == ["ускоренная"] and only_ytdlp.views == 1002 and only_ytdlp.duration_sec == 92.0
    assert only_ytdlp.url == f"https://www.youtube.com/watch?v={only_ytdlp.youtube_id}"

    # a doua oară nici API-ul, nici yt-dlp nu mai sunt chemate
    yt.calls.clear()
    fake.calls.clear()
    again = s.search_deep("Rampampam", "Minelli")
    assert [e for e, _ in yt.calls if e == "search"] == [] and fake.calls == [] and not again.from_api
    assert len(again.from_ytdlp) == ALL_YTDLP and len(again.candidates) == len(report.candidates)


def test_statisticile_din_api_au_intaietate_dar_nu_sterg_ce_a_adus_yt_dlp(clock, yt):
    extra = [ytdlp_entry("aaaaaaaaaa1", view_count=5, duration=1, description="scurtă"), ytdlp_entry("yyyyyyyyyy1")]
    fake = FakeYtdlp(extra={"Noapte pe A2": extra})
    report = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=fake).search_deep("Noapte pe A2")
    by_id = {c.youtube_id: c for c in report.candidates}
    known = by_id["aaaaaaaaaa1"]  # e și în răspunsul `videos` salvat
    assert known.views == 1284302 and known.duration_sec == 128 and "spotify" in known.description
    assert known.channel_subscribers == 182000
    unknown = by_id["yyyyyyyyyy1"]  # API-ul nu știe de el
    assert unknown.views == 1200 and unknown.duration_sec == 95.0 and unknown.tags == [] and unknown.category_id is None


def test_cu_cota_terminata_cautarea_adanca_da_tot_ce_gaseste_yt_dlp(clock):
    yt = PagedYouTube()
    fake = FakeYtdlp()
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, daily_units=0, ytdlp=fake)
    report = s.search_deep("Rampampam", "Minelli")
    assert yt.calls == []  # cota e zero: API-ul nu e chemat deloc
    assert report.skipped and not report.complete and not report.from_api and not report.from_cache
    assert len(report.from_ytdlp) == ALL_YTDLP and len(report.candidates) == 3 * ALL_YTDLP
    assert all(c.views is not None and c.views >= 1000 and c.duration_sec >= 90 for c in report.candidates)
    assert all(c.channel == "Fast Vibes" and c.channel_subscribers is None for c in report.candidates)


def test_cand_youtube_zice_cota_cautarea_adanca_ramane_cu_yt_dlp(clock):
    yt = FakeYouTube(quota_error_on="search")
    report = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=FakeYtdlp()).search_deep("Rampampam", "Minelli")
    assert yt.count("search") == 1 and report.skipped and not report.from_api
    assert len(report.candidates) == 3 * ALL_YTDLP and all(c.views is not None for c in report.candidates)


def test_cu_yt_dlp_oprit_cautarea_adanca_e_ca_inainte(clock):
    yt = PagedYouTube()
    s = Searcher(Cache(":memory:"), fetch=yt, clock=clock, ytdlp=False)
    assert s.search_ytdlp("Rampampam", "Minelli") == ({}, [], [])
    report = s.search_deep("Rampampam", "Minelli")
    api_queries = sum(pages for _, _, pages in search.DEEP_QUERIES)
    assert report.from_ytdlp == [] and len(report.from_api) == api_queries
    assert len(report.candidates) == 3 * api_queries
    assert all(c.views is None and c.duration_sec is None for c in report.candidates)  # PagedYouTube nu dă statistici


def test_data_urcarii_vine_din_api_pentru_ce_a_gasit_doar_yt_dlp(clock):
    def fetch(endpoint: str, params: dict) -> dict:
        if endpoint != "videos":
            return {"items": []}
        ids = params["id"].split(",")
        return {"items": [{"id": i, "snippet": {"publishedAt": "2024-05-06T07:08:09Z"}} for i in ids]}

    report = Searcher(Cache(":memory:"), fetch=fetch, clock=clock, ytdlp=FakeYtdlp()).search_deep("Rampampam", "Minelli")
    assert report.candidates and all(c.published_at == "2024-05-06T07:08:09Z" for c in report.candidates)
    assert all(c.views is not None and c.views >= 1000 for c in report.candidates)  # rămân vizualizările din yt-dlp
