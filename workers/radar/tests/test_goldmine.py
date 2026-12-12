import json
from datetime import UTC, datetime
from pathlib import Path

from multivers_contracts import RadarVideo, Track, Variant

from multivers_radar.goldmine import goldmine, summarize, trend_pct

MOCKS = Path(__file__).parents[3] / "packages" / "contracts" / "mocks"
NOW = datetime(2026, 12, 12, tzinfo=UTC)


def load(name):
    return json.loads((MOCKS / f"{name}.json").read_text(encoding="utf-8"))


TRACK = Track.model_validate(load("track_noapte"))
VIDEOS = [RadarVideo.model_validate(r) for r in load("radar")]
VARIANTS = [Variant.model_validate(r) for r in load("variants_noapte")]


def video(**kw):
    base = dict(
        id="rdr_x",
        track_id=TRACK.id,
        youtube_id="x",
        url="u",
        title="t",
        channel="c",
        variant_type="sped_up",
        match_pct=90,
        views=100,
        found_at=NOW,
    )
    return RadarVideo.model_validate({**base, **kw})


def test_vizualizari_varianta_de_top_si_oficiale():
    vids = [
        video(id="rdr_1", views=500, variant_type="slowed_reverb", channel="a"),
        video(id="rdr_2", views=300, variant_type="sped_up", channel="b"),
        video(id="rdr_3", views=400, variant_type="sped_up", channel="b"),
        video(id="rdr_4", views=9999, status="ignored"),
        video(id="rdr_5", views=50, track_id="trk_alta"),
    ]
    item = summarize(TRACK, vids, VARIANTS, NOW)
    assert item.unofficial_views == 1200
    assert item.top_variant == "sped_up"
    assert [(d.variant_type, d.views) for d in item.demand] == [("sped_up", 700), ("slowed_reverb", 500)]
    assert item.videos_count == 3 and item.channels_count == 2
    ready = {v.type for v in VARIANTS if v.track_id == TRACK.id and v.status == "ready" and v.type != "original"}
    assert item.official_variants == min(len(ready), 6)


def test_fara_videouri_nu_e_in_mina():
    assert summarize(TRACK, [], VARIANTS) is None


def test_trendul_compara_cu_perioada_anterioara():
    vids = [
        video(views=300, found_at=datetime(2026, 12, 1, tzinfo=UTC)),
        video(views=200, found_at=datetime(2026, 11, 1, tzinfo=UTC)),
    ]
    assert trend_pct(vids, NOW, 30) == 50.0
    assert trend_pct(vids[:1], NOW, 30) == 0.0


def test_mina_pe_datele_de_test_e_sortata():
    tracks = [Track.model_validate(t["track"] if "track" in t else t) for t in load("tracks")]
    items = goldmine(tracks, VIDEOS, VARIANTS, NOW)
    assert items
    assert [i.unofficial_views for i in items] == sorted((i.unofficial_views for i in items), reverse=True)
