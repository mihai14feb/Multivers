import subprocess

import pytest

from multivers_clips import crop_filter, cut_audio, cut_video, thumbnail
from multivers_clips.cut import probe_size


def test_crop_pe_filmare_orizontala():
    assert crop_filter(1920, 1080) == "scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:1166:0,format=yuv420p"


def test_crop_pe_filmare_verticala_ramane_intreaga():
    assert crop_filter(1080, 1920) == "scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:0:0,format=yuv420p"


def test_crop_pe_patrat():
    assert crop_filter(1000, 1000) == "scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:420:0,format=yuv420p"


def test_crop_refuza_dimensiuni_zero():
    with pytest.raises(ValueError):
        crop_filter(0, 100)


def _ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def _duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


def test_taie_video_la_9_16_si_reia_clipul_scurt(tmp_path):
    src, dst, thumb = tmp_path / "in.mp4", tmp_path / "out.mp4", tmp_path / "t.jpg"
    _ffmpeg("-f", "lavfi", "-i", "testsrc=s=640x360:r=30:d=1", "-pix_fmt", "yuv420p", str(src))
    cut_video(src, dst, duration_sec=2.5)  # sursa are 1 s: se reia
    assert probe_size(dst) == (1080, 1920)
    assert abs(_duration(dst) - 2.5) < 0.1
    thumbnail(dst, thumb, at_sec=1.0)
    assert thumb.stat().st_size > 1000


def test_taie_audio_pe_secventa(tmp_path):
    src, dst = tmp_path / "in.wav", tmp_path / "out.wav"
    _ffmpeg("-f", "lavfi", "-i", "sine=f=220:d=6", str(src))
    cut_audio(src, dst, start_sec=2.0, duration_sec=3.0)
    assert abs(_duration(dst) - 3.0) < 0.05
