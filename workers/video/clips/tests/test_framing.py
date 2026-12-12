"""Încadrarea pe artist, pe filmări sintetice făcute cu ffmpeg."""

import subprocess

import numpy as np
import pytest

from multivers_clips import crop_filter
from multivers_clips.cut import WIDTH, HEIGHT, cut_video, probe_size
from multivers_clips.framing import best_center, column_scores, subject_center

SKIN = "0xE0A080"  # o nuanță de piele: Cb ≈ 101, Cr ≈ 163


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def film(path, box=None, size="1280x720", bg="0x1a1a2a", d=3):
    """O filmare cu un dreptunghi care se mișcă: box = (x ca expresie de timp, y, lățime, înălțime, culoare)."""
    args = ["-f", "lavfi", "-i", f"color=c={bg}:s={size}:r=30:d={d}"]
    if box:
        x, y, w, h, color = box
        args += ["-f", "lavfi", "-i", f"color=c={color}:s={w}x{h}:r=30:d={d}",
                 "-filter_complex", f"[0][1]overlay=x='{x}':y={y}:eval=frame"]
    ffmpeg(*args, "-pix_fmt", "yuv420p", str(path))
    return path


RIGHT = ("900+25*sin(t*4)", 120, 120, 320, SKIN)  # un „om” în culoarea pielii, pe la 75 % din lățime


def test_artistul_din_dreapta(tmp_path):
    # un „om” în culoarea pielii, care se mișcă puțin, pe la 75 % din lățime
    src = film(tmp_path / "dreapta.mp4", RIGHT)
    assert subject_center(src, WIDTH, HEIGHT) == pytest.approx(0.75, abs=0.06)


def test_miscarea_fara_piele_conteaza_si_ea(tmp_path):
    src = film(tmp_path / "stanga.mp4", ("200+60*sin(t*5)", 200, 120, 200, "0x3060ff"))
    assert subject_center(src, WIDTH, HEIGHT) == pytest.approx(0.2, abs=0.08)


def test_fara_nimic_ramane_mijlocul(tmp_path):
    src = film(tmp_path / "gol.mp4")
    assert subject_center(src, WIDTH, HEIGHT) == 0.5


def test_fundalul_in_culoarea_pielii_nu_pacaleste(tmp_path):
    src = film(tmp_path / "lemn.mp4", bg=SKIN)
    assert subject_center(src, WIDTH, HEIGHT) == 0.5


def test_filmarea_verticala_ramane_cum_e(tmp_path):
    src = film(tmp_path / "vertical.mp4", ("50", 300, 100, 300, SKIN), size="1080x1920")
    assert subject_center(src, WIDTH, HEIGHT) == 0.5
    assert crop_filter(1080, 1920, center_x=0.1) == "scale=1080:1920,crop=1080:1920:0:0"


def test_cadrul_se_opreste_la_margini():
    assert crop_filter(1920, 1080, center_x=0.0) == "scale=3414:1920,crop=1080:1920:0:0"
    assert crop_filter(1920, 1080, center_x=1.0) == "scale=3414:1920,crop=1080:1920:2334:0"
    assert crop_filter(1920, 1080, center_x=0.75) == "scale=3414:1920,crop=1080:1920:2020:0"
    assert crop_filter(1920, 1080) == "scale=3414:1920,crop=1080:1920:1167:0"  # implicit, mijlocul


def test_un_om_static_in_stanga_si_unul_care_danseaza_in_dreapta(tmp_path):
    # pielea are greutate mai mare: omul din stânga câștigă, dar cadrul nu sare la margine
    two = tmp_path / "doi.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=0x1a1a2a:s=1280x720:r=30:d=3",
           "-f", "lavfi", "-i", f"color=c={SKIN}:s=140x360:r=30:d=3",
           "-f", "lavfi", "-i", "color=c=0x3060ff:s=120x200:r=30:d=3",
           "-filter_complex", "[0][1]overlay=x=260:y=100[a];[a][2]overlay=x='1000+80*sin(t*6)':y=300:eval=frame",
           "-pix_fmt", "yuv420p", str(two))
    assert subject_center(two, WIDTH, HEIGHT) == pytest.approx(330 / 1280, abs=0.08)


def test_scorul_prefera_mijlocul_la_egalitate():
    assert best_center(np.ones(160), 51) == 0.5
    assert best_center(np.zeros(160), 51) == 0.5


def test_tot_clipul_e_taiat_pe_artist(tmp_path):
    src = film(tmp_path / "dreapta.mp4", RIGHT)
    dst = tmp_path / "vertical.mp4"
    center = cut_video(src, dst, duration_sec=2.0)
    assert center == pytest.approx(0.75, abs=0.06) and probe_size(dst) == (1080, 1920)
    # în cadrul vertical, „omul” e pe la mijloc, nu tăiat afară
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", str(dst), "-frames:v", "1", "-vf", "scale=108:192",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frame = np.frombuffer(raw, np.uint8).reshape(192, 108, 3)
    cols = column_scores(frame[None])
    skin_cols = np.nonzero(cols > 0.5)[0]
    assert skin_cols.size > 0 and 20 < skin_cols.mean() < 88


def test_fara_urmarire_ramane_mijlocul(tmp_path):
    src = film(tmp_path / "dreapta.mp4", ("900", 120, 120, 320, SKIN))
    assert cut_video(src, tmp_path / "v.mp4", duration_sec=1.0, follow_subject=False) == 0.5
