import json

from multivers_contracts import ClipJob, JobResult, ReleaseExportJob, VariantJob, report

from conftest import upload


def test_demo_catalog_is_seeded(demo):
    client, _, _ = demo
    items = client.get("/tracks").json()
    assert len(items) == 6
    noapte = next(i for i in items if i["track"]["id"] == "trk_noapte")
    assert [v["type"] for v in noapte["variants"]] == ["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke"]
    assert noapte["unofficial_count"] == 2  # doar videourile radar „noi”
    assert noapte["clips_count"] == 4


def test_upload_starts_analysis_separation_and_radar(empty):
    client, ctx, rec = empty
    track = upload(client)
    assert track["id"].startswith("trk_") and track["master_key"].endswith("master.wav")
    assert ctx.files.exists(track["master_key"])
    assert sorted(c["kind"] for c in rec.calls) == ["analyze", "radar_scan", "separate"]
    assert len(client.get(f"/tracks/{track['id']}/jobs").json()) == 3


def test_upload_refuses_mp3_with_romanian_message(empty):
    client, _, _ = empty
    r = client.post("/tracks", data={"title": "A", "artist": "B"}, files={"master": ("piesa.mp3", b"ID3", "audio/mpeg")})
    assert r.status_code == 415
    body = r.json()
    assert body["error"] == "bad_file" and "WAV sau FLAC" in body["message"]


def test_variants_wait_for_separation_and_clips_wait_for_variants(empty):
    client, _, rec = empty
    track = upload(client)
    separate_id = rec.of("separate")[0]["job_id"]
    r = client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up", "slowed_reverb"], "hook_langs": ["ro", "en"]})
    assert r.status_code == 202
    kinds = sorted(j["kind"] for j in r.json())
    assert kinds == ["clip", "clip", "variant", "variant"]

    variant_calls = rec.of("variant")
    assert all(c["depends_on"] == [separate_id] for c in variant_calls)
    payload = VariantJob.model_validate(variant_calls[0]["payload"])
    assert payload.stems["vocals"] == f"tracks/{track['id']}/stems/vocals.wav"
    assert payload.variant.params.tempo_pct == 20  # valorile implicite pentru sped up

    clip_calls = rec.of("clip")  # pornite după răspuns, cu textele scrise
    assert len(clip_calls) == 2
    variant_job_ids = {c["job_id"] for c in variant_calls}
    for call in clip_calls:
        assert call["depends_on"][0] in variant_job_ids
        clip = ClipJob.model_validate(call["payload"]).clip
        assert {h.lang for h in clip.hooks} == {"ro", "en"}
        assert all(len(h.text) <= 60 for h in clip.hooks)


def test_worker_result_is_applied(empty):
    client, ctx, rec = empty
    track = upload(client)
    jobs = client.post(f"/tracks/{track['id']}/variants", json={"types": ["sped_up"], "generate_clips": False}).json()
    job = jobs[0]
    variant = VariantJob.model_validate(rec.of("variant")[0]["payload"]).variant

    report(ctx.redis, job["id"], status="running", progress=40, step="Schimb tempo-ul")
    assert client.get(f"/variants/{variant.id}").json()["status"] == "queued"
    assert client.get(f"/jobs/{job['id']}").json()["progress"] == 40
    assert client.get(f"/variants/{variant.id}").json()["status"] == "processing"

    done = variant.model_copy(update={"status": "ready", "lufs": -14.0, "bpm": 154.0, "duration_sec": 160.0})
    report(ctx.redis, job["id"], status="done", progress=100, step="Gata",
           result=JobResult(kind="variant", data=done.model_dump(mode="json")))
    assert client.get(f"/jobs/{job['id']}").json()["status"] == "done"
    v = client.get(f"/variants/{variant.id}").json()
    assert v["status"] == "ready" and v["lufs"] == -14.0


def test_failed_job_marks_variant_failed(empty):
    client, ctx, rec = empty
    track = upload(client)
    job = client.post(f"/tracks/{track['id']}/variants", json={"types": ["bass_boost"], "generate_clips": False}).json()[0]
    report(ctx.redis, job["id"], status="failed", progress=0, error="Pistele separate lipsesc din stocare.")
    body = client.get(f"/jobs/{job['id']}").json()
    assert body["status"] == "failed" and "lipsesc" in body["error"]
    assert client.get(f"/variants/{job['target_id']}").json()["status"] == "failed"


def test_sse_sends_state_of_finished_job(empty):
    client, ctx, _ = empty
    track = upload(client)
    job = client.get(f"/tracks/{track['id']}/jobs").json()[0]
    report(ctx.redis, job["id"], status="done", progress=100, step="Gata")
    with client.stream("GET", f"/jobs/{job['id']}/events") as r:
        text = "".join(r.iter_text())
    data = [json.loads(line[5:]) for line in text.splitlines() if line.startswith("data:")]
    assert data[-1]["status"] == "done" and data[-1]["progress"] == 100


def test_approval_flow(demo):
    client, _, _ = demo
    approval = client.post("/tracks/trk_noapte/approval").json()
    token = approval["token"]
    assert client.get(f"/approvals/{token}").json()["track_title"] == "Noapte pe A2"
    decisions = [{"variant_id": i["variant_id"], "decision": "approved"} for i in approval["items"]]
    signed = client.post(f"/approvals/{token}", json={"decisions": decisions}).json()
    assert signed["submitted_at"] and all(i["decision"] == "approved" for i in signed["items"])
    assert client.get("/variants/var_noapte_slowed_reverb").json()["approval"] == "approved"
    again = client.post(f"/approvals/{token}", json={"decisions": decisions})
    assert again.status_code == 409 and "deja" in again.json()["message"]


def test_release_needs_every_approval_before_export(demo):
    client, _, rec = demo
    release = client.get("/tracks/trk_noapte/release").json()
    assert {i["variant_type"] for i in release["items"]} == {"sped_up", "slowed_reverb", "bass_boost", "acapella"}
    assert next(c for c in release["checklist"] if c["key"] == "approval")["detail"] == "3 / 4 · 1 clip nevăzut de artist"  # clp_noapte_4, acapella aprobată, se randează încă
    blocked = client.post("/tracks/trk_noapte/release/export")
    assert blocked.status_code == 409

    approval = client.post("/tracks/trk_noapte/approval").json()
    client.post(f"/approvals/{approval['token']}",
                json={"decisions": [{"variant_id": i["variant_id"], "decision": "approved"} for i in approval["items"]]})
    r = client.post("/tracks/trk_noapte/release/export")
    assert r.status_code == 202
    payload = ReleaseExportJob.model_validate(rec.of("release_export")[0]["payload"])
    assert payload.release.package_key == "tracks/trk_noapte/release/rel_noapte.zip"
    assert payload.release.release_date.isoformat() == "2026-12-18"  # păstrează data din programare


def test_radar_action_and_goldmine(demo):
    client, _, _ = demo
    new = client.get("/radar", params={"status": "new"}).json()
    assert len(new) == 4
    r = client.post(f"/radar/{new[0]['id']}/action", json={"action": "claim"})
    assert r.json()["status"] == "claimed"
    mine = client.get("/goldmine").json()
    assert mine[0]["title"] == "Strada Lipscani"
    assert [g["unofficial_views"] for g in mine] == sorted([g["unofficial_views"] for g in mine], reverse=True)


def test_mashup_fits_rank_compatible_tracks_first(demo):
    client, _, rec = demo
    fits = client.get("/mashups/fits", params={"track_a_id": "trk_noapte"}).json()
    by_b = {f["track_b_id"]: f for f in fits}
    assert by_b["trk_vara"]["keys_compatible"] is True  # Fa minor ↔ La♭ major, relative
    assert by_b["trk_neon"]["keys_compatible"] is False
    assert fits[0]["score_pct"] >= fits[-1]["score_pct"]
    r = client.post("/mashups", json={"track_a_id": "trk_noapte", "track_b_id": "trk_vara"})
    assert r.status_code == 202 and rec.of("mashup")


def test_unknown_track_and_unready_file(demo):
    client, _, _ = demo
    r = client.get("/tracks/trk_nu_exista")
    assert r.status_code == 404 and "Nu am găsit piesa" in r.json()["message"]
    r = client.get("/variants/var_noapte_karaoke/audio")
    assert r.status_code == 404 and "nu e gata" in r.json()["message"]


def test_clip_edit_rerenders(demo):
    client, _, rec = demo
    r = client.patch("/clips/clp_noapte_1", json={"hooks": [{"lang": "ro", "text": "noaptea pe A2 cu geamurile jos"}]})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "queued" and body["hooks"][0]["text"].startswith("noaptea")
    assert rec.of("clip")
    too_long = client.patch("/clips/clp_noapte_1", json={"hooks": [{"lang": "ro", "text": "x" * 61}]})
    assert too_long.status_code == 422 and too_long.json()["error"] == "invalid"


def test_bucata_ascultata_de_radar_se_poate_reda(demo, tmp_path, monkeypatch):
    from app.routers import insights

    client, _, _ = demo
    video = client.get("/radar").json()[0]
    monkeypatch.setattr(insights, "RADAR_AUDIO", tmp_path)
    assert video["has_clip"] is False and client.get(f"/radar/{video['id']}/clip").status_code == 404
    (tmp_path / f"{video['youtube_id']}.webm").write_bytes(b"webm")
    assert next(v for v in client.get("/radar").json() if v["id"] == video["id"])["has_clip"] is True
    r = client.get(f"/radar/{video['id']}/clip")
    assert r.status_code == 200 and r.content == b"webm" and r.headers["content-type"] == "audio/webm"
