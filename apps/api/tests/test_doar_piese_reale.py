"""scripts/doar_piese_reale.py: scoate piesele demo, păstrează piesele reale."""

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient
from multivers_contracts import RadarVideo, Track

from app.main import create_app
from app.store import Store
from conftest import make_ctx, upload

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "doar_piese_reale.py"


def load_script():
    spec = importlib.util.spec_from_file_location("doar_piese_reale", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_raman_doar_piesele_reale(tmp_path, monkeypatch):
    ctx, _ = make_ctx(tmp_path, seed=True)
    with TestClient(create_app(ctx)) as client:
        real = upload(client, "Rampampam")
        ctx.store.put("radar", RadarVideo(id="rdr_real", track_id=real["id"], youtube_id="abc", url="https://youtu.be/abc",
                                          title="Rampampam (sped up)", channel="cineva", variant_type="sped_up",
                                          match_pct=95, views=1000, found_at="2026-12-12T00:00:00Z"))
        assert len(ctx.store.list("track", Track)) == 7
    obiecte = tmp_path / "obiecte"
    (obiecte / "multivers" / "tracks" / "trk_noapte").mkdir(parents=True)
    (obiecte / "multivers" / "tracks" / "trk_noapte" / "master.wav").write_bytes(b"RIFF")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("MULTIVERS_STORAGE", "local")
    monkeypatch.setenv("MULTIVERS_STORAGE_DIR", str(obiecte))
    from app.settings import get_settings

    get_settings.cache_clear()
    script = load_script()
    assert script.main(["--arata"]) == 0
    assert len(Store(f"sqlite:///{tmp_path}/test.db").list("track", Track)) == 7  # --arata nu schimbă nimic
    assert script.main([]) == 0
    get_settings.cache_clear()

    store = Store(f"sqlite:///{tmp_path}/test.db")
    assert [t.title for t in store.list("track", Track)] == ["Rampampam"]
    assert [r.id for r in store.list("radar", RadarVideo)] == ["rdr_real"]
    for kind in ("variant", "clip", "goldmine", "approval", "release", "job"):
        from sqlmodel import Session, select

        from app.store import Record

        with Session(store.engine) as s:
            left = s.exec(select(Record).where(Record.kind == kind)).all()
        assert all(r.track_id == real["id"] for r in left), kind
    assert not (obiecte / "multivers" / "tracks" / "trk_noapte").exists()
    assert list(tmp_path.glob("test-inainte-de-curatare-*.db"))  # copia bazei


def test_mina_de_aur_din_radar_cand_nu_mai_sunt_date_demo(empty):
    client, ctx, _ = empty
    real = upload(client, "Rampampam")
    for i, (vt, views) in enumerate([("sped_up", 1_100_000), ("original", 22_000_000), ("sped_up", 50_000), ("slowed_reverb", 60_000)]):
        ctx.store.put("radar", RadarVideo(id=f"rdr_{i}", track_id=real["id"], youtube_id=f"v{i}", url=f"https://youtu.be/v{i}",
                                          title=f"Rampampam {vt}", channel=f"canal{i % 3}", variant_type=vt,
                                          match_pct=95, views=views, found_at="2026-12-12T00:00:00Z"))
    [g] = client.get("/goldmine").json()
    # reîncărcarea originalului (22 mil.) rămâne în Radar, dar nu e o variantă neoficială
    assert g["title"] == "Rampampam" and g["unofficial_views"] == 1_210_000 and g["videos_count"] == 3 and g["channels_count"] == 2
    assert g["top_variant"] == "sped_up" and g["trend_pct"] == 0
    assert [d["variant_type"] for d in g["demand"]] == ["sped_up", "slowed_reverb"]


def test_mina_de_aur_numara_doar_ce_e_confirmat_dupa_sunet(empty):
    client, ctx, _ = empty
    real = upload(client, "Rampampam")
    rows = [("sped_up", 1_000, 83.0, None), ("slowed_reverb", 500, 22.0, None), ("bass_boost", 70, 5.0, "listener"),
            ("original", 9_000_000, 86.0, None),  # un video cu versuri: reîncărcare a originalului, numărată separat
            ("sped_up", 21_000_000, None, None)]  # ultimul: altă piesă cu titlu asemănător, neascultată încă
    for i, (vt, views, pct, judge) in enumerate(rows):
        ctx.store.put("radar", RadarVideo(id=f"rdr_{i}", track_id=real["id"], youtube_id=f"v{i}", url=f"https://youtu.be/v{i}",
                                          title=f"Rampampam {vt}", channel=f"canal{i}", variant_type=vt, match_pct=95,
                                          views=views, found_at="2026-12-12T00:00:00Z", audio_pct=pct, audio_judge=judge))
    [g] = client.get("/goldmine").json()
    assert g["unofficial_views"] == 1_070 and g["videos_count"] == 2 and g["top_variant"] == "sped_up"
    assert (g["reuploads_count"], g["reuploads_views"], g["candidates_count"]) == (1, 9_000_000, 1)
