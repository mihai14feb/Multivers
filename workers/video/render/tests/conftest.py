import json
import subprocess
from pathlib import Path

import fakeredis
import pytest
from multivers_contracts.storage import LocalClient, put_bytes

from multivers_render import worker

MOCKS = Path(__file__).resolve().parents[4] / "packages" / "contracts" / "mocks"


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


@pytest.fixture
def redis(monkeypatch):
    client = fakeredis.FakeRedis()
    monkeypatch.setattr(worker, "_redis", lambda: client)
    return client


@pytest.fixture
def store(tmp_path, monkeypatch):
    client = LocalClient(tmp_path / "obiecte")
    monkeypatch.setattr(worker, "_storage", lambda: (client, "multivers"))
    return client


@pytest.fixture
def payload():
    """ClipJob pentru clp_noapte_1 (slowed + reverb), din datele de test ale contractului."""
    track = json.loads((MOCKS / "track_noapte.json").read_text(encoding="utf-8"))
    variants = json.loads((MOCKS / "variants_noapte.json").read_text(encoding="utf-8"))
    clips = json.loads((MOCKS / "clips_noapte.json").read_text(encoding="utf-8"))
    clip = next(c for c in clips if c["id"] == "clp_noapte_1")
    variant = next(v for v in variants if v["id"] == clip["variant_id"])
    track["footage_keys"] = [f"tracks/{track['id']}/footage/altul.mp4", f"tracks/{track['id']}/footage/{clip['source_file']}"]
    return {"track": track, "variant": variant, "clip": clip, "_variants": variants, "_clips": clips}


@pytest.fixture
def media(store, payload, tmp_path):
    """Pune în stocare o variantă de 40 s (tobele intră la 16 s) și un clip orizontal de 3 s."""
    wav, mp4 = tmp_path / "v.wav", tmp_path / "c.mp4"
    beat = 60 / 72
    ffmpeg("-f", "lavfi", "-i",
           f"aevalsrc='0.04*sin(2*PI*220*t)+0.6*gte(t-16,0)*sin(2*PI*55*mod(t-16,{beat}))*exp(-9*mod(t-16,{beat}))':s=44100:d=40",
           str(wav))
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=3", "-pix_fmt", "yuv420p", str(mp4))
    clip = payload["clip"]
    put_bytes(store, "multivers", payload["variant"]["audio_key"], wav.read_bytes(), "audio/wav")
    put_bytes(store, "multivers", f"tracks/{clip['track_id']}/footage/{clip['source_file']}", mp4.read_bytes(), "video/mp4")
    return store
