import io
import json
import os
import subprocess
import zipfile

import pytest
from multivers_contracts import Clip, Release, manifest_bytes
from multivers_contracts.jobs import job_key, parse_state
from multivers_contracts.storage import get_bytes, put_bytes

from multivers_render import remotion, worker

from .conftest import ffmpeg

JOB = "job_test_1"


@pytest.fixture(autouse=True)
def clip_job(payload):
    """ClipJob-ul curat; cheile cu „_” din fixture sunt doar pentru testul de export."""
    payload.pop("_variants"), payload.pop("_clips")


def state(redis):
    return parse_state(redis.hgetall(job_key(JOB)))


@pytest.fixture
def fake_render(monkeypatch):
    """Înlocuiește Remotion: verifică materialul pregătit și scrie un MP4 mic."""
    seen = {}

    def render(composition_id, props, media_dir, output, on_progress=lambda _p: None):
        seen.update(composition=composition_id, props=props,
                    files=sorted(p.name for p in media_dir.iterdir()))
        for name in (props["audioUrl"], props["videoUrl"]):
            if name:
                dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                            str(media_dir / name)], capture_output=True, text=True, check=True).stdout)
                seen[name] = dur
        on_progress(50)
        ffmpeg("-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=2", "-pix_fmt", "yuv420p", str(output))

    monkeypatch.setattr(remotion, "render", render)
    return seen


def test_randeaza_si_trimite_clipul_gata(redis, media, payload, fake_render):
    worker.render_clip(JOB, payload)

    s = state(redis)
    assert s["status"] == "done" and s["progress"] == 100 and s["error"] is None
    assert s["result"]["kind"] == "clip"
    clip = Clip.model_validate(s["result"]["data"])
    assert clip.status == "ready"
    assert 15.0 <= clip.start_sec <= 25.0  # secvența cu tobe, nu începutul liniștit
    assert get_bytes(media, "multivers", clip.video_key)[4:8] == b"ftyp"
    assert get_bytes(media, "multivers", clip.thumb_key)[:2] == b"\xff\xd8"

    assert fake_render["composition"] == "HookMare"
    assert fake_render["props"]["hookText"] == "când pui piesa pe repeat la 3 noaptea"
    assert fake_render["props"]["caption"] == "varianta slowed e aici · link în bio"
    assert fake_render["props"]["lang"] == "ro"
    assert abs(fake_render["audio.wav"] - 15) < 0.1 and abs(fake_render["video.mp4"] - 15) < 0.1


def test_fara_clipul_artistului_randeaza_pe_fundal(redis, store, media, payload, fake_render):
    payload["clip"]["source_file"] = None
    worker.render_clip(JOB, payload)
    assert state(redis)["status"] == "done"
    assert fake_render["props"]["videoUrl"] == ""


def test_varianta_lipsa_da_eroare_in_romana(redis, store, payload, fake_render):
    with pytest.raises(worker.JobError):
        worker.render_clip(JOB, payload)
    s = state(redis)
    assert s["status"] == "failed"
    assert "lipsește din stocare" in s["error"]


def test_eroarea_de_randare_ajunge_in_interfata(redis, media, payload, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("Chrome nu a pornit")

    monkeypatch.setattr(remotion, "render", boom)
    with pytest.raises(RuntimeError):
        worker.render_clip(JOB, payload)
    s = state(redis)
    assert s["status"] == "failed" and "Chrome nu a pornit" in s["error"]


def test_fara_node_eroarea_spune_ce_sa_instalezi(redis, media, payload, monkeypatch):
    monkeypatch.setattr(remotion.shutil, "which", lambda tool: None if tool == "node" else "/usr/bin/" + tool)
    with pytest.raises(remotion.ToolMissing):
        worker.render_clip(JOB, payload)
    assert "Instalează Node 22" in state(redis)["error"]


def test_varianta_scurta_scurteaza_clipul(redis, store, payload, fake_render, tmp_path):
    wav = tmp_path / "scurt.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=f=220:d=8", str(wav))
    put_bytes(store, "multivers", payload["variant"]["audio_key"], wav.read_bytes(), "audio/wav")
    worker.render_clip(JOB, payload)
    assert state(redis)["status"] == "done"
    assert abs(fake_render["props"]["durationSec"] - 8) < 0.1
    assert abs(fake_render["audio.wav"] - 8) < 0.1


@pytest.fixture
def fake_stock(monkeypatch, tmp_path):
    """Pixabay simulat: o filmare orizontală de 3 s, descărcată ca MP4 adevărat."""
    from multivers_clips import Stock

    calls = []

    def fetch_json(url):
        calls.append(url)
        return {"hits": [{"id": 77, "pageURL": "https://pixabay.com/videos/id-77/", "duration": 20, "user": "Autor Pixabay",
                          "videos": {"medium": {"url": "https://cdn.pixabay.com/video/77_medium.mp4", "width": 1920,
                                                "height": 1080, "size": 900_000}}}]}

    def fetch_file(url, dst):
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=3", "-pix_fmt", "yuv420p", str(dst))

    monkeypatch.setattr(worker, "make_stock", lambda: Stock(tmp_path / "stoc", key="k", fetch_json=fetch_json,
                                                             fetch_file=fetch_file))
    return calls


def test_clipul_fara_filmare_ia_una_de_pe_pixabay(redis, media, payload, fake_render, fake_stock):
    payload["clip"].update(source="pexels", source_file=None, license={"provider": "pexels"})
    worker.render_clip(JOB, payload)
    s = state(redis)
    assert s["status"] == "done" and len(fake_stock) == 1
    assert fake_render["props"]["videoUrl"] == "video.mp4" and abs(fake_render["video.mp4"] - 15) < 0.1
    data = s["result"]["data"]
    assert data["license"] == {"provider": "pixabay", "author": "Autor Pixabay", "url": "https://pixabay.com/videos/id-77/"}
    assert data["source_file"] == "pixabay_77_medium.mp4"


def test_autorul_filmarii_apare_pe_clip(redis, media, payload, fake_render, fake_stock):
    payload["clip"].update(source="pexels", source_file=None)
    worker.render_clip(JOB, payload)
    assert fake_render["props"]["credit"] == "video: Autor Pixabay / Pixabay"


def test_filmarea_artistului_nu_are_mentiune(redis, media, payload, fake_render):
    worker.render_clip(JOB, payload)
    assert "credit" not in fake_render["props"]


def test_filmarea_aleasa_de_om_are_prioritate(redis, media, payload, fake_render, fake_stock):
    payload["clip"].update(source="pexels", source_file="pixabay_77_medium.mp4")
    worker.render_clip(JOB, payload)
    assert any("id=77" in url for url in fake_stock)  # cerută după id, nu căutată
    assert state(redis)["result"]["data"]["source_file"] == "pixabay_77_medium.mp4"


def test_rezerva_se_descarca_dinainte(monkeypatch, tmp_path, fake_stock, capsys):
    from multivers_render import rezerva

    assert rezerva.main([]) == 0
    out = capsys.readouterr().out
    assert "slowed_reverb" in out and "Gata" in out


def test_fara_pixabay_clipul_iese_pe_fundal(redis, media, payload, fake_render, monkeypatch, tmp_path):
    from multivers_clips import Stock

    def offline(_url):
        raise OSError("fără net")

    monkeypatch.setattr(worker, "make_stock", lambda: Stock(tmp_path / "gol", key="k", fetch_json=offline))
    payload["clip"].update(source="pexels", source_file=None)
    worker.render_clip(JOB, payload)
    assert state(redis)["status"] == "done" and fake_render["props"]["videoUrl"] == ""


def test_filmarea_artistului_are_prioritate_fata_de_pixabay(redis, media, payload, fake_render, fake_stock):
    payload["clip"]["source"] = "pexels"  # filmarea e totuși în footage_keys, sub source_file
    worker.render_clip(JOB, payload)
    assert fake_stock == [] and fake_render["props"]["videoUrl"] == "video.mp4"


def test_incadrarea_se_poate_opri_din_env(monkeypatch):
    monkeypatch.delenv("MULTIVERS_INCADRARE", raising=False)
    assert worker.follow_subject() is True
    monkeypatch.setenv("MULTIVERS_INCADRARE", "mijloc")
    assert worker.follow_subject() is False


def test_cheia_filmarii_vine_din_footage_keys():
    keys = ["tracks/trk_1/footage/a.mp4", "tracks/trk_1/footage/clip b.mov"]
    assert worker.footage_key(keys, "clip b.mov") == "tracks/trk_1/footage/clip b.mov"
    assert worker.footage_key(keys, "b.mov") is None  # doar numele întreg, nu un sfârșit de nume
    assert worker.footage_key(keys, None) is None
    assert worker.footage_key([], "a.mp4") is None


def test_filmarea_care_nu_e_in_footage_keys_nu_se_citeste(redis, media, payload, fake_render):
    payload["track"]["footage_keys"] = []
    worker.render_clip(JOB, payload)
    assert fake_render["props"]["videoUrl"] == ""


def test_rezultatul_schimba_doar_campurile_luate_de_api(redis, media, payload, fake_render):
    worker.render_clip(JOB, payload)
    data = state(redis)["result"]["data"]
    changed = {k for k, v in data.items() if payload["clip"].get(k) != v}
    assert changed <= {"status", "start_sec", "video_key", "thumb_key"}


def test_pachetul_de_lansare(redis, store):
    from .conftest import MOCKS

    track = json.loads((MOCKS / "track_noapte.json").read_text(encoding="utf-8"))
    release = json.loads((MOCKS / "release_noapte.json").read_text(encoding="utf-8"))
    variants = json.loads((MOCKS / "variants_noapte.json").read_text(encoding="utf-8"))
    clips = json.loads((MOCKS / "clips_noapte.json").read_text(encoding="utf-8"))
    release["manifest_signature"] = "c2VtbmF0dXJh"
    release["package_key"] = None
    in_release = {i["variant_id"] for i in release["items"]}
    for v in variants:
        if v["id"] in in_release and v.get("audio_key"):
            put_bytes(store, "multivers", v["audio_key"], b"RIFF" + v["id"].encode(), "audio/wav")
    put_bytes(store, "multivers", clips[0]["video_key"], b"mp4-" + clips[0]["id"].encode(), "video/mp4")

    worker.export_release(JOB, {"track": track, "release": release, "variants": variants, "clips": clips})

    s = state(redis)
    assert s["status"] == "done" and s["result"]["kind"] == "release"
    done = Release.model_validate(s["result"]["data"])
    assert done.package_key == f"tracks/{track['id']}/release/{release['id']}.zip"
    z = zipfile.ZipFile(io.BytesIO(get_bytes(store, "multivers", done.package_key)))
    names = z.namelist()
    assert z.read("manifest.json") == manifest_bytes(Release.model_validate(release))
    assert z.read("manifest.sig") == b"c2VtbmF0dXJh"
    assert f"clipuri/{clips[0]['id']}.mp4" in names
    assert sum(n.startswith("audio/") for n in names) >= 1
    assert sum(n.startswith("clipuri/") for n in names) == 1  # clipurile fără fișier sunt sărite


def test_exportul_cu_date_gresite_raporteaza_eroarea(redis, store):
    with pytest.raises(Exception):
        worker.export_release(JOB, {"track": {}})
    assert state(redis)["status"] == "failed"


def test_fiecare_stil_din_contract_are_sablon():
    from multivers_contracts.enums import TemplateStyle

    assert {remotion.composition_for(s) for s in TemplateStyle} == {"HookMare", "VersuriPeEcran", "InainteDupa", "Reactie"}


def test_versuri_pe_ecran_primeste_beat_urile(redis, media, payload, fake_render):
    payload["clip"]["template_style"] = "versuri_pe_ecran"
    worker.render_clip(JOB, payload)
    beats = fake_render["props"]["beats"]
    assert fake_render["composition"] == "VersuriPeEcran"
    assert len(beats) >= 10 and beats == sorted(beats) and beats[-1] <= 15


def test_inainte_dupa_pune_originalul_apoi_varianta(redis, media, store, payload, fake_render, tmp_path):
    master = tmp_path / "master.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=f=330:d=40", str(master))
    put_bytes(store, "multivers", payload["track"]["master_key"], master.read_bytes(), "audio/wav")
    payload["clip"]["template_style"] = "inainte_dupa"
    worker.render_clip(JOB, payload)

    props = fake_render["props"]
    assert fake_render["composition"] == "InainteDupa"
    assert props["splitSec"] == 5.0 and props["beforeLabel"] == "original" and props["afterLabel"] == "slowed + reverb"
    assert abs(fake_render["audio.wav"] - 10) < 0.1  # varianta: restul clipului
    assert "before.wav" in fake_render["files"]
    assert props["durationSec"] == 15


def test_inainte_dupa_fara_master_ramane_cu_varianta(redis, media, payload, fake_render):
    payload["clip"]["template_style"] = "inainte_dupa"
    worker.render_clip(JOB, payload)
    assert "beforeAudioUrl" not in fake_render["props"]
    assert abs(fake_render["audio.wav"] - 15) < 0.1


def test_pozitia_in_original_tine_cont_de_tempo(payload):
    from multivers_contracts import Variant

    slowed = Variant.model_validate(payload["variant"])
    assert worker.original_position(slowed, 10.0) == pytest.approx(10 * (1 + slowed.params.tempo_pct / 100))
    assert worker.before_split(15) == 5.0 and worker.before_split(8) == 2.8


@pytest.mark.skipif(os.environ.get("MULTIVERS_E2E") != "1", reason="randare reală, ~2 minute pe stil: MULTIVERS_E2E=1")
@pytest.mark.parametrize("style", ["hook_mare", "versuri_pe_ecran", "inainte_dupa", "reactie"])
def test_cap_coada_cu_remotion(redis, media, store, payload, tmp_path, style):
    payload["clip"]["template_style"] = style
    master = tmp_path / "master.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=f=330:d=40", str(master))
    put_bytes(store, "multivers", payload["track"]["master_key"], master.read_bytes(), "audio/wav")
    steps = []
    pubsub = redis.pubsub()
    pubsub.subscribe(f"jobs:{JOB}")
    worker.render_clip(JOB, payload)
    while (msg := pubsub.get_message()) is not None:
        if msg["type"] == "message":
            steps.append(msg["data"].decode())

    clip = Clip.model_validate(state(redis)["result"]["data"])
    out = tmp_path / "clip.mp4"
    out.write_bytes(get_bytes(media, "multivers", clip.video_key))
    (tmp_path / "thumb.jpg").write_bytes(get_bytes(media, "multivers", clip.thumb_key))
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate:format=duration",
                            "-of", "default=nw=1", str(out)], capture_output=True, text=True, check=True).stdout
    assert "codec_name=h264" in probe and "codec_name=aac" in probe
    assert "width=1080" in probe and "height=1920" in probe and "r_frame_rate=30/1" in probe
    assert len(steps) > 20  # progresul a ajuns pe canal
    keep = os.environ.get("MULTIVERS_E2E_OUT")
    if keep:
        os.makedirs(keep, exist_ok=True)
        for name in ("clip.mp4", "thumb.jpg"):
            (tmp_path / name).replace(os.path.join(keep, f"{style}-{name}"))
        with open(os.path.join(keep, f"{style}-progres.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(steps))
    # fișierul randat de Remotion trece verificarea (cel mult cu observații), iar planul e lângă clip
    plan = json.loads(get_bytes(media, "multivers", worker.plan_key(clip.track_id, clip.id)))
    failed = [c["name"] for c in plan["verification"]["checks"] if not c["ok"]]
    print(f"verificare {style}: {plan['status']} {failed} cadru {plan['crop']['status']}")
    assert plan["verification"]["status"] in ("READY", "REVIEW"), failed


# ---- cadrul fix pe dovezi, planul de lângă clip și verificarea fișierului randat ----------------------------------------

def read_clip_plan(store, payload):
    clip = payload["clip"]
    return json.loads(get_bytes(store, "multivers", worker.plan_key(clip["track_id"], clip["id"])))


def test_planul_de_langa_clip_spune_ce_cadru_s_a_folosit(redis, media, payload, fake_render):
    worker.render_clip(JOB, payload)
    plan = read_clip_plan(media, payload)
    # filmarea de test e o miră care se mișcă peste tot: nicio dovadă, deci mijlocul, cu LOW_SIGNAL
    assert plan["schema_version"] == 1 and plan["footage"] == payload["clip"]["source_file"]
    assert (plan["crop"]["status"], plan["crop"]["source"]) == ("LOW_SIGNAL", "center")
    assert plan["crop"]["filter"] == "scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:1166:0,format=yuv420p"
    assert plan["locks"] == {"crop": False}
    # randarea falsă din teste scrie 2 s fără sunet: verificarea o prinde, dar clipul se salvează (implicit doar notează)
    assert plan["status"] == "FAILED" and state(redis)["status"] == "done"
    failed = {c["name"] for c in plan["verification"]["checks"] if not c["ok"]}
    assert {"audio_stream", "duration_as_planned"} <= failed


def test_verificarea_stricta_opreste_clipul_care_pica(redis, media, payload, fake_render, monkeypatch):
    monkeypatch.setenv("MULTIVERS_VERIFICARE", "strict")
    with pytest.raises(worker.JobError):
        worker.render_clip(JOB, payload)
    s = state(redis)
    assert s["status"] == "failed" and "verificarea" in s["error"] and "audio_stream" in s["error"]


def test_corectia_omului_se_aplica_la_urmatoarea_randare(redis, media, payload, fake_render, capsys):
    from multivers_render import cadru

    clip = payload["clip"]
    assert cadru.run([clip["track_id"], clip["id"]], media, "multivers") == 0  # încă fără plan
    assert cadru.run([clip["track_id"], clip["id"], "--centru", "0.25"], media, "multivers") == 0
    worker.render_clip(JOB, payload)
    plan = read_clip_plan(media, payload)
    assert (plan["crop"]["status"], plan["crop"]["source"]) == ("MANUAL", "manual")
    assert plan["crop"]["center"] == pytest.approx(0.25, abs=0.002) and plan["locks"] == {"crop": True}
    assert plan["manual_center"] == 0.25

    worker.render_clip(JOB, payload)  # rămâne blocat și la a doua randare
    assert read_clip_plan(media, payload)["crop"]["status"] == "MANUAL"
    assert cadru.run([clip["track_id"], clip["id"]], media, "multivers") == 0
    assert "Blocat de om: da" in capsys.readouterr().out

    assert cadru.run([clip["track_id"], clip["id"], "--deblocheaza"], media, "multivers") == 0
    worker.render_clip(JOB, payload)
    assert read_clip_plan(media, payload)["crop"]["status"] == "LOW_SIGNAL"
    assert cadru.run([clip["track_id"], clip["id"], "--centru", "1.4"], media, "multivers") == 2


def test_un_plan_stricat_sau_de_alta_versiune_nu_opreste_clipul(redis, media, payload, fake_render):
    clip = payload["clip"]
    key = worker.plan_key(clip["track_id"], clip["id"])
    for broken in (b"{nu e json", json.dumps({"schema_version": 7, "locks": {"crop": True}, "manual_center": 0.9}).encode()):
        put_bytes(media, "multivers", key, broken, "application/json")
        worker.render_clip(JOB, payload)
        assert state(redis)["status"] == "done" and read_clip_plan(media, payload)["crop"]["status"] == "LOW_SIGNAL"


def test_fara_filmare_planul_nu_are_cadru(redis, store, media, payload, fake_render):
    payload["clip"]["source_file"] = None
    worker.render_clip(JOB, payload)
    plan = read_clip_plan(media, payload)
    assert plan["crop"] is None and plan["footage"] is None
