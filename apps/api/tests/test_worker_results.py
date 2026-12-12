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


def test_filmarea_de_rezerva_ajunge_in_fisa_clipului(demo):
    client, ctx, _ = demo
    clip = ctx.store.list("clip", Clip, track_id="trk_noapte")[0]
    job = ctx.jobs.create("clip", track_id="trk_noapte", target_id=clip.id, payload=None, defer=True)
    licenta = {"provider": "pixabay", "author": "Ana Pop", "url": "https://pixabay.com/videos/id-1/"}
    trimis = clip.model_copy(update={"status": "ready"}).model_dump(mode="json") | {"source_file": "pixabay-1.mp4", "license": licenta}
    _finish(ctx, job.id, "clip", trimis)
    c = ctx.store.get("clip", clip.id, Clip)
    assert c.source_file == "pixabay-1.mp4" and c.license.provider == "pixabay" and c.license.author == "Ana Pop"


def test_rescanarea_radar_pastreaza_decizia_omului(demo):
    client, ctx, _ = demo
    video = ctx.store.list("radar", RadarVideo, track_id="trk_noapte")[0]
    ctx.store.put("radar", video.model_copy(update={"status": "partner"}))
    job = ctx.jobs.create("radar_scan", track_id="trk_noapte", target_id="trk_noapte", payload=None, defer=True)
    trimis = video.model_copy(update={"status": "new", "views": video.views + 10}).model_dump(mode="json")
    _finish(ctx, job.id, "radar", [trimis])
    v = ctx.store.get("radar", video.id, RadarVideo)
    assert v.status == "partner" and v.views == video.views + 10


def test_rescanarea_radar_scoate_ce_nu_mai_gaseste(demo):
    """De exemplu videourile scoase după sunet; cele la care omul a hotărât ceva rămân."""
    client, ctx, _ = demo
    old = ctx.store.list("radar", RadarVideo, track_id="trk_noapte")
    assert len(old) >= 3
    kept, decided, gone = old[0], old[1], old[2:]
    ctx.store.put("radar", decided.model_copy(update={"status": "claimed"}))
    other = ctx.store.list("radar", RadarVideo)
    others = [v.id for v in other if v.track_id != "trk_noapte"]
    job = ctx.jobs.create("radar_scan", track_id="trk_noapte", target_id="trk_noapte", payload=None, defer=True)
    _finish(ctx, job.id, "radar", [kept.model_dump(mode="json")])
    left = {v.id for v in ctx.store.list("radar", RadarVideo, track_id="trk_noapte")}
    untouched = [g for g in gone if g.status == "new"]
    assert untouched and left == {kept.id, decided.id} | {g.id for g in gone if g.status != "new"}
    assert all(ctx.store.get("radar", g.id, RadarVideo) is None for g in untouched)
    assert all(ctx.store.get("radar", i, RadarVideo) is not None for i in others)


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
    assert "pagina de lansare" in r.json()["message"]  # ISRC-ul se adaugă cu PATCH /tracks/{id}, fără reîncărcare
    client.patch(f"/tracks/{tid}", json={"isrc": "RO-A12-26-00900"})
    assert client.post(f"/tracks/{tid}/release/export").json()["error"] == "not_approved"  # trece de ISRC


def _ready_variants(client, ctx, types):
    from multivers_contracts import Variant

    r = client.post("/tracks", data={"title": "Respinse", "artist": "Artist Demo", "isrc": "RO-A12-26-00902"},
                    files={"master": ("master.wav", b"RIFF" + b"\x00" * 64, "audio/wav")})
    tid = r.json()["id"]
    client.post(f"/tracks/{tid}/variants", json={"types": types, "generate_clips": False})
    variants = {v.type: v for v in ctx.store.list("variant", Variant, track_id=tid)}
    for v in variants.values():
        ctx.store.put("variant", v.model_copy(update={"status": "ready"}))
    return tid, {k: ctx.store.get("variant", v.id, Variant) for k, v in variants.items()}


def _decide(ctx, variant, decision):
    ctx.store.put("variant", variant.model_copy(update={"approval": decision}))


def test_variantele_respinse_ies_din_pachet_iar_restul_pleaca(empty):
    from multivers_contracts import ReleaseExportJob

    client, ctx, rec = empty
    tid, v = _ready_variants(client, ctx, ["sped_up", "slowed_reverb", "bass_boost", "karaoke"])
    _decide(ctx, v["sped_up"], "approved"); _decide(ctx, v["slowed_reverb"], "approved")
    _decide(ctx, v["bass_boost"], "rejected"); _decide(ctx, v["karaoke"], "rejected")
    release = client.get(f"/tracks/{tid}/release").json()
    assert {i["variant_type"] for i in release["items"]} == {"sped_up", "slowed_reverb"}
    check = next(c for c in release["checklist"] if c["key"] == "approval")
    assert check["done"] and check["detail"] == "2 / 2 · 2 respinse, în afara pachetului"
    r = client.post(f"/tracks/{tid}/release/export")
    assert r.status_code == 202, r.text
    payload = ReleaseExportJob.model_validate(rec.of("release_export")[-1]["payload"])
    assert {i.variant_type for i in payload.release.items} == {"sped_up", "slowed_reverb"}
    assert {x.type for x in payload.variants} == {"sped_up", "slowed_reverb"}  # audio-ul respins nu ajunge în ZIP


def test_exportul_asteapta_variantele_fara_raspuns(empty):
    client, ctx, _ = empty
    tid, v = _ready_variants(client, ctx, ["sped_up", "slowed_reverb"])
    _decide(ctx, v["sped_up"], "approved")
    r = client.post(f"/tracks/{tid}/release/export")
    assert r.status_code == 409 and r.json()["error"] == "not_approved"
    assert r.json()["message"].startswith("1 variantă așteaptă răspunsul artistului")


def test_exportul_cu_toate_respinse_spune_ce_e_de_facut(empty):
    client, ctx, _ = empty
    tid, v = _ready_variants(client, ctx, ["sped_up", "slowed_reverb"])
    _decide(ctx, v["sped_up"], "rejected"); _decide(ctx, v["slowed_reverb"], "rejected")
    r = client.post(f"/tracks/{tid}/release/export")
    assert r.status_code == 409 and r.json()["error"] == "all_rejected"
    assert "Regenerează" in r.json()["message"]


def test_clipul_editat_dupa_aprobare_nu_pleaca_fara_artist(empty):
    """Întrebarea lui Iustin (14:35Z): după aprobare, un hook editat face clipul nou; artistul trebuie să-l vadă."""
    client, ctx, _ = empty
    tid, v = _ready_variants(client, ctx, ["sped_up"])
    import json
    from pathlib import Path

    row = json.loads((Path(__file__).resolve().parents[3] / "packages/contracts/mocks/clips_noapte.json").read_text())[1]
    clip = Clip.model_validate({**row, "id": "clp_test_1", "track_id": tid, "variant_id": v["sped_up"].id,
                                "status": "ready", "approval": "approved"})
    ctx.store.put("clip", clip)
    _decide(ctx, v["sped_up"], "approved")
    assert client.post(f"/tracks/{tid}/release/export").status_code == 202

    r = client.patch(f"/clips/{clip.id}", json={"caption_cta": "Text nou, după aprobare"})
    assert r.status_code == 200, r.text
    r = client.post(f"/tracks/{tid}/release/export")
    assert r.status_code == 409 and r.json()["error"] == "not_approved"
    assert r.json()["message"].startswith("1 clip făcut sau editat după aprobare n-a fost văzut de artist")
    check = next(c for c in client.get(f"/tracks/{tid}/release").json()["checklist"] if c["key"] == "approval")
    assert not check["done"] and check["detail"] == "1 / 1 · 1 clip nevăzut de artist"

    # cererea nouă de aprobare: decizia artistului trece și pe clip
    token = client.post(f"/tracks/{tid}/approval").json()["token"]
    ctx.store.put("clip", ctx.store.get("clip", clip.id, Clip).model_copy(update={"status": "ready"}))
    r = client.post(f"/approvals/{token}", json={"decisions": [{"variant_id": v["sped_up"].id, "decision": "approved"}]})
    assert r.status_code == 200, r.text
    assert client.post(f"/tracks/{tid}/release/export").status_code == 202


# --------------------------------------------------------------------------- fișiere pe bucăți (Range)


def test_byte_range():
    import pytest
    from app.routers.items import byte_range

    assert byte_range(None, 100) is None
    assert byte_range("bytes=0-", 100) == (0, 99)
    assert byte_range("bytes=0-1", 100) == (0, 1)
    assert byte_range("bytes=10-500", 100) == (10, 99)
    assert byte_range("bytes=-20", 100) == (80, 99)
    assert byte_range("bytes=-500", 100) == (0, 99)
    assert byte_range("bytes=0-1, 5-9", 100) is None  # mai multe intervale: trimitem tot
    assert byte_range("items=0-1", 100) is None
    assert byte_range("bytes=abc", 100) is None
    for bad in ("bytes=100-", "bytes=50-10", "bytes=-0"):
        with pytest.raises(ValueError):
            byte_range(bad, 100)


def test_masterul_se_descarca_si_pe_bucati(empty):
    client, _, _ = empty
    track = upload(client)
    url = f"/tracks/{track['id']}/master"
    full = client.get(url)
    assert full.status_code == 200 and full.headers["accept-ranges"] == "bytes" and len(full.content) == 68
    part = client.get(url, headers={"Range": "bytes=4-9"})
    assert part.status_code == 206 and part.content == full.content[4:10]
    assert part.headers["content-range"] == "bytes 4-9/68"
    assert client.get(url, headers={"Range": "bytes=0-"}).status_code == 206
    out = client.get(url, headers={"Range": "bytes=999-"})
    assert out.status_code == 416 and out.headers["content-range"] == "bytes */68"


# --------------------------------------------------------------------------- intrări greșite


def test_isrc_gresit_da_mesaj_nu_eroare_de_server(empty):
    client, _, _ = empty
    r = client.post("/tracks", data={"title": "A", "artist": "B", "isrc": "abc"}, files={"master": ("m.wav", b"RIFF" + b"\x00" * 64, "audio/wav")})
    assert r.status_code == 422 and "ISRC" in r.json()["message"]


def test_isrc_cu_litere_mici_e_acceptat(empty):
    client, _, _ = empty
    r = client.post("/tracks", data={"title": "A", "artist": "B", "isrc": " ro-a12-26-00900 "},
                    files={"master": ("m.wav", b"RIFF" + b"\x00" * 64, "audio/wav")})
    assert r.status_code == 201 and r.json()["isrc"] == "RO-A12-26-00900"


# --------------------------------------------------------------------------- job-uri: reporniri și dependențe


def test_job_pierdut_la_repornirea_redis_e_marcat_esuat(empty):
    from multivers_contracts import Variant, job_key

    client, ctx, _ = empty
    track = upload(client)
    job = client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up"], "generate_clips": False}).json()[0]
    ctx.redis.delete(job_key(job["id"]))  # Redis repornit, fără date
    j = client.get(f"/jobs/{job['id']}").json()
    assert j["status"] == "failed" and "Redis" in j["error"]
    assert ctx.store.get("variant", job["target_id"], Variant).status == "failed"


def test_jobul_demo_supravietuieste_repornirii_redis(demo):
    from multivers_contracts import job_key

    from app.seed import restore_demo_job

    client, ctx, _ = demo
    job = next(j for j in client.get("/tracks/trk_noapte/jobs").json() if j["status"] == "running")
    ctx.redis.flushall()
    restore_demo_job(ctx)
    assert ctx.redis.exists(job_key(job["id"]))
    assert client.get(f"/jobs/{job['id']}").json()["status"] == "running"


def test_rezultatul_trimis_cat_api_ul_era_oprit_se_aplica_la_pornire(empty):
    from multivers_contracts import Variant, VariantJob

    client, ctx, rec = empty
    track = upload(client)
    job = client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up"], "generate_clips": False}).json()[0]
    variant = VariantJob.model_validate(rec.of("variant")[0]["payload"]).variant
    report(ctx.redis, job["id"], status="done", progress=100, step="Gata",
           result=JobResult(kind="variant", data=variant.model_copy(update={"status": "ready", "lufs": -14.0}).model_dump(mode="json")))
    assert ctx.store.get("variant", variant.id, Variant).status == "queued"  # nimeni n-a ascultat
    assert ctx.jobs.sync_unfinished() >= 1
    assert ctx.store.get("variant", variant.id, Variant).status == "ready"


def test_regenerarea_nu_dubleaza_clipurile_si_pastreaza_textul_editat(empty):
    client, ctx, rec = empty
    track = upload(client)
    client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up"], "hook_langs": ["ro"]})
    clips = ctx.store.list("clip", Clip, track_id=track["id"])
    assert len(clips) == 1
    ctx.store.put("clip", clips[0].model_copy(update={"caption_cta": "scris de om"}))
    rec.calls.clear()
    jobs = client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up"], "hook_langs": ["ro"]}).json()
    clips = ctx.store.list("clip", Clip, track_id=track["id"])
    assert len(clips) == 1 and clips[0].caption_cta == "scris de om" and clips[0].status == "queued"
    variant_job = next(j for j in jobs if j["kind"] == "variant")
    clip_call = rec.of("clip")[0]
    assert clip_call["depends_on"] == [variant_job["id"]] and clip_call["payload"]["clip"]["caption_cta"] == "scris de om"


def test_clipul_editat_asteapta_jobul_variantei_lui(empty):
    client, ctx, rec = empty
    track = upload(client)
    jobs = client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up", "slowed_reverb"], "hook_langs": ["ro"]}).json()
    clips = {c.variant_id: c for c in ctx.store.list("clip", Clip, track_id=track["id"])}
    by_target = {j["target_id"]: j["id"] for j in jobs if j["kind"] == "variant"}
    rec.calls.clear()
    for variant_id, clip in clips.items():
        assert client.patch(f"/clips/{clip.id}", json={"caption_cta": "nou"}).status_code == 200
        assert rec.of("clip")[-1]["depends_on"] == [by_target[variant_id]]


def test_separarea_esuata_opreste_variantele_si_clipurile_care_asteptau(empty):
    from multivers_contracts import Variant

    client, ctx, rec = empty
    track = upload(client)
    separate = rec.of("separate")[0]
    jobs = client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up"], "hook_langs": ["ro"]}).json()
    report(ctx.redis, separate["job_id"], status="failed", progress=0, error="Nu pot citi masterul.")
    ctx.jobs.sync(separate["job_id"])
    after = {j["id"]: j for j in client.get(f"/tracks/{track['id']}/jobs").json()}
    for j in jobs:
        assert after[j["id"]]["status"] == "failed" and "eșuat" in after[j["id"]]["error"], j["kind"]
    assert ctx.store.list("variant", Variant, track_id=track["id"])[0].status == "failed"
    assert ctx.store.list("clip", Clip, track_id=track["id"])[0].status == "failed"


def test_cors_pentru_reteaua_locala(empty):
    client, _, _ = empty
    ok = client.get("/health", headers={"Origin": "http://192.168.1.20:3000"})
    assert ok.headers.get("access-control-allow-origin") == "http://192.168.1.20:3000"
    no = client.get("/health", headers={"Origin": "https://exemplu.ro"})
    assert "access-control-allow-origin" not in no.headers


def test_clipurile_demo_gata_au_video_si_miniatura(demo):
    """Nota Anei (14:45Z): clp_noapte_1 și clp_noapte_3 dădeau 404 la video și miniatură."""
    client, ctx, _ = demo
    for cid in ("clp_noapte_1", "clp_noapte_2", "clp_noapte_3"):
        assert client.get(f"/clips/{cid}/video").status_code == 200, cid
        assert client.get(f"/clips/{cid}/thumb").status_code == 200, cid
    from app.seed import restore_demo_media

    assert restore_demo_media(ctx) == 0  # a doua oară nu mai scrie nimic

