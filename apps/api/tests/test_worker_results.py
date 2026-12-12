"""Rezultatele worker-elor nu șterg ce s-a schimbat între timp în baza de date."""

from multivers_contracts import Clip, JobResult, RadarVideo, Track, report

from conftest import upload


def _finish(ctx, job_id, kind, data):
    report(ctx.redis, job_id, status="done", progress=100, step="Gata", result=JobResult(kind=kind, data=data))
    ctx.jobs.sync(job_id)


def test_separarea_nu_sterge_tempo_ul_gasit_de_analiza(empty):
    client, ctx, rec = empty
    track = upload(client)
    analyze, separate = rec.of("analyze")[0], rec.of("separate")[0]
    analizat = {**analyze["payload"]["track"], "bpm": 128.0, "key": "La minor", "duration_sec": 161.0}
    _finish(ctx, analyze["job_id"], "track", analizat)
    _finish(ctx, separate["job_id"], "track", separate["payload"]["track"])  # Track-ul vechi, fără bpm
    t = ctx.store.get("track", track["id"], Track)
    assert (t.bpm, t.key, t.duration_sec) == (128.0, "La minor", 161.0)


def test_analiza_nu_sterge_filmarile_incarcate_intre_timp(empty):
    client, ctx, rec = empty
    track = upload(client)
    stored = ctx.store.get("track", track["id"], Track)
    ctx.store.put("track", stored.model_copy(update={"footage_keys": [f"tracks/{track['id']}/footage/a.mp4"]}))
    analyze = rec.of("analyze")[0]
    _finish(ctx, analyze["job_id"], "track", {**analyze["payload"]["track"], "bpm": 100.0})
    t = ctx.store.get("track", track["id"], Track)
    assert t.bpm == 100.0 and t.footage_keys == [f"tracks/{track['id']}/footage/a.mp4"]


def test_clipul_randat_pastreaza_hook_ul_editat(demo):
    client, ctx, _ = demo
    clip = ctx.store.list("clip", Clip, track_id="trk_noapte")[0]
    editat = clip.model_copy(update={"caption_cta": "Text nou, scris de om"})
    ctx.store.put("clip", editat)
    job = ctx.jobs.create("clip", track_id="trk_noapte", target_id=clip.id, payload=None, defer=True)
    trimis = clip.model_copy(update={"status": "ready", "start_sec": 42.0}).model_dump(mode="json")
    _finish(ctx, job.id, "clip", trimis)
    c = ctx.store.get("clip", clip.id, Clip)
    assert c.caption_cta == "Text nou, scris de om" and c.start_sec == 42.0 and c.status == "ready"


def test_rescanarea_radar_pastreaza_decizia_omului(demo):
    client, ctx, _ = demo
    video = ctx.store.list("radar", RadarVideo, track_id="trk_noapte")[0]
    ctx.store.put("radar", video.model_copy(update={"status": "partner"}))
    job = ctx.jobs.create("radar_scan", track_id="trk_noapte", target_id="trk_noapte", payload=None, defer=True)
    trimis = video.model_copy(update={"status": "new", "views": video.views + 10}).model_dump(mode="json")
    _finish(ctx, job.id, "radar", [trimis])
    v = ctx.store.get("radar", video.id, RadarVideo)
    assert v.status == "partner" and v.views == video.views + 10


def test_numele_filmarii_e_curatat():
    from app.routers.tracks import footage_name

    assert footage_name("C:\\Users\\Ana\\Clip: scena 1.mp4", "clip1.mp4") == "Clip_ scena 1.mp4"
    assert footage_name("../../afara.mp4", "clip1.mp4") == "afara.mp4"
    assert footage_name("..", "clip1.mp4") == "clip1.mp4"
    assert footage_name(None, "clip2.mov") == "clip2.mov"


def test_filmarea_se_incarca_la_cheia_din_track(empty):
    client, ctx, _ = empty
    track = upload(client)
    r = client.post(f"/tracks/{track['id']}/footage", files={"files": ("Scena: noapte.mp4", b"\x00\x00\x00\x18ftyp", "video/mp4")})
    assert r.status_code == 200, r.text
    key = r.json()["footage_keys"][0]
    assert key == f"tracks/{track['id']}/footage/Scena_ noapte.mp4" and ctx.files.exists(key)


def test_exportul_fara_isrc_spune_de_ce(empty):
    from multivers_contracts import Variant

    client, ctx, _ = empty
    r = client.post("/tracks", data={"title": "Fără ISRC", "artist": "Artist Demo"},
                    files={"master": ("master.wav", b"RIFF" + b"\x00" * 64, "audio/wav")})
    tid = r.json()["id"]
    client.post(f"/tracks/{tid}/variants", json={"types": ["sped_up"], "generate_clips": False})
    v = ctx.store.list("variant", Variant, track_id=tid)[0]
    ctx.store.put("variant", v.model_copy(update={"status": "ready"}))
    r = client.post(f"/tracks/{tid}/release/export")
    assert r.status_code == 409 and r.json()["error"] == "missing_isrc"
