import os
import subprocess

import pytest
from multivers_contracts import Clip
from multivers_contracts.jobs import job_key, parse_state
from multivers_contracts.storage import get_bytes

from multivers_render import remotion, worker

from .conftest import ffmpeg

JOB = "job_test_1"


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


def test_stilurile_fara_sablon_folosesc_hook_mare():
    assert remotion.composition_for("hook_mare") == "HookMare"
    assert remotion.composition_for("reactie") == "HookMare"


@pytest.mark.skipif(os.environ.get("MULTIVERS_E2E") != "1", reason="randare reală, ~2 minute: MULTIVERS_E2E=1")
def test_cap_coada_cu_remotion(redis, media, payload, tmp_path):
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
            (tmp_path / name).replace(os.path.join(keep, name))
        with open(os.path.join(keep, "progres.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(steps))
