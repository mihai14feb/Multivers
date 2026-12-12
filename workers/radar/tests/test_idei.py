import csv
import io
import json
from datetime import date
from pathlib import Path

from multivers_contracts import RadarVideo, TrackListItem

from multivers_radar import idei

MOCKS = Path(__file__).parents[3] / "packages" / "contracts" / "mocks"
ITEMS = [TrackListItem.model_validate(r) for r in json.loads((MOCKS / "tracks.json").read_text(encoding="utf-8"))]
VIDEOS = [RadarVideo.model_validate(r) for r in json.loads((MOCKS / "radar.json").read_text(encoding="utf-8"))]


def video(**kw):
    base = dict(id="rdr_x", track_id="trk_noapte", youtube_id="x", url="u", title="t", channel="c", variant_type="sped_up",
                match_pct=95, views=1000, found_at="2026-12-10T10:00:00Z")
    return RadarVideo.model_validate(base | kw)


def test_eticheta_din_titlu():
    assert idei.eticheta(video(title="NOAPTE PE A2 nightcore")) == "nightcore"
    assert idei.eticheta(video(title="Noapte pe A2 8D AUDIO", variant_type="original")) == "8d"
    assert idei.eticheta(video(title="Noapte pe A2 (sped up)")) == "sped_up"


def test_catalog_ordonat_dupa_aur():
    rows = idei.catalog(ITEMS, VIDEOS)
    assert [r["track_id"] for r in rows[:2]] == ["trk_lipscani", "trk_neon"]
    noapte = next(r for r in rows if r["track_id"] == "trk_noapte")
    assert noapte["aur"] == 97551 and noapte["lipsa"] == [("nightcore", 97551)]
    assert noapte["total"] == 1284302 + 842117 + 213940 + 97551
    assert next(r for r in rows if r["track_id"] == "trk_vara")["aur"] == 0


def test_catalog_ignora_reurcarile_si_ignoratele():
    vs = [video(views=500, variant_type="original"), video(views=300, status="ignored"), video(views=200, title="x slowed", variant_type="slowed_reverb")]
    row = next(r for r in idei.catalog(ITEMS, vs) if r["track_id"] == "trk_noapte")
    assert row["total"] == 200 and row["aur"] == 0 and row["acoperire_pct"] == 100


def test_alerte_prag_si_videouri_noi():
    vs = [video(youtube_id="a", title="nightcore", views=400_000), video(youtube_id="b", views=120_000),
          video(youtube_id="c", variant_type="bass_boost", views=50_000)]
    out = idei.alerte(vs, {"a": 100_000, "b": 100_000})
    assert [(a["eticheta"], a["pct"]) for a in out] == [("nightcore", 300), ("bass_boost", None)]
    assert out[0]["crestere"] == 300_000


def test_alerte_sub_minim():
    assert idei.alerte([video(youtube_id="a", views=5_000)], {}) == []


def test_calendar_vineri_si_cote():
    ev = idei.calendar([("sped_up", 750), ("nightcore", 900), ("slowed_reverb", 250)], date(2026, 12, 13), clipuri=4)
    lans = [e for e in ev if e["ce"] == "lansare"]
    assert [(e["eticheta"], e["cand"].date()) for e in lans] == [("sped_up", date(2026, 12, 18)), ("slowed_reverb", date(2026, 12, 25))]
    clips = [e for e in ev if e["ce"] == "clip"]
    assert sum(e["eticheta"] == "sped_up" for e in clips) == 3 and sum(e["eticheta"] == "slowed_reverb" for e in clips) == 1
    assert [e["cand"].strftime("%d %H:%M") for e in clips if e["eticheta"] == "sped_up"] == ["18 19:00", "18 21:00", "19 19:00"]
    assert idei.vineri(date(2026, 12, 18)) == date(2026, 12, 18)


def test_calendar_gol():
    assert idei.calendar([("nightcore", 10)], date(2026, 12, 13)) == []


def test_ics():
    text = idei.ics(idei.calendar([("sped_up", 1)], date(2026, 12, 13), clipuri=1), "Noapte pe A2")
    assert text.startswith("BEGIN:VCALENDAR") and text.count("BEGIN:VEVENT") == 2
    assert "DTSTART;VALUE=DATE:20261218" in text and "DTSTART;TZID=Europe/Bucharest:20261218T190000" in text


def test_content_id_si_csv():
    rows = idei.content_id(VIDEOS)
    assert [r["id"] for r in rows] == ["rdr_3", "rdr_2", "rdr_6", "rdr_4", "rdr_1"]
    assert rows[-1]["revendicat"]
    data = list(csv.reader(io.StringIO(idei.csv_content_id(rows, {"trk_noapte": "RO-A12-26-00417"}))))
    assert data[0][0] == "video_id" and len(data) == 6
    assert data[2][7] == "RO-A12-26-00417" and data[1][7] == "" and data[-1][8] == "revendicat"
