"""Geometria cadrului fix 9:16: numerele de referință din cerință."""

import subprocess

import pytest

from multivers_clips.crop import feasible_interval, filter_chain, geometry, origin_for_target

HD = geometry(1920, 1080)


def test_filmarea_hd_scalata():
    assert (HD.scaled_w, HD.scaled_h, HD.max_x, HD.wide) == (3414, 1920, 2334, True)


@pytest.mark.parametrize("target, origin", [(360, 100), (960, 1166), (1560, 2234)])
def test_originile_de_referinta(target, origin):
    assert origin_for_target(HD, target) == origin


def test_lantul_de_referinta():
    assert filter_chain(HD, 100) == "scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:100:0,format=yuv420p"


def test_mijlocul_e_originea_1166():
    assert HD.center_x == 1166 and filter_chain(HD).endswith("crop=1080:1920:1166:0,format=yuv420p")


def test_originea_se_opreste_la_margini_si_e_para():
    assert origin_for_target(HD, 0) == 0 and origin_for_target(HD, 1920) == 2334
    assert all(origin_for_target(HD, x) % 2 == 0 for x in range(0, 1921, 37))


def test_interval_fezabil():
    # leftMin = max(0, max(R − C)) = max(0, 1080 − 1080) = 0; leftMax = min(W − C, min(L)) = min(2334, 260) = 260
    assert feasible_interval([(260, 900), (400, 1080)], HD) == (0, 260)
    assert feasible_interval([(1500, 2400)], HD) == (1320, 1500)
    assert feasible_interval([], HD) == (0, 2334)


def test_interval_gol_cand_subiectele_sunt_prea_departe():
    # leftMin = 1800 − 1080 = 720 > leftMax = 100: niciun cadru fix nu le cuprinde pe amândouă
    assert feasible_interval([(100, 400), (1500, 1800)], HD) is None


def test_intervalul_se_rotunjeste_spre_interior():
    assert feasible_interval([(261.4, 1341.2)], HD) == (262, 260) or feasible_interval([(261.4, 1341.2)], HD) is None
    assert feasible_interval([(301, 1379)], HD) == (300, 300)


def test_filmare_verticala_si_patrata():
    tall = geometry(1080, 1920)
    assert (tall.scaled_w, tall.scaled_h, tall.wide, tall.max_x) == (1080, 1920, False, 0)
    assert origin_for_target(tall, 100) == 0
    square = geometry(1000, 1000)
    assert square.scaled_w == 1920 and square.center_x == 420
    narrow = geometry(1080, 2400)  # mai înaltă decât 9:16: se taie sus și jos
    assert (narrow.scaled_w, narrow.scaled_h, narrow.center_y) == (1080, 2400, 240)
    assert filter_chain(narrow) == "scale=1080:-2:flags=lanczos,setsar=1,crop=1080:1920:0:240,format=yuv420p"


def test_refuza_dimensiuni_zero_si_cadru_in_afara_filmarii():
    with pytest.raises(ValueError):
        geometry(0, 100)
    with pytest.raises(ValueError):
        filter_chain(HD, 2336)


@pytest.mark.parametrize("target, origin", [(360, 100), (960, 1166), (1560, 2234)])
def test_ffmpeg_taie_exact_unde_spune_lantul(tmp_path, target, origin):
    """O dungă albă de 2 px la x = țintă trebuie să ajungă la mijlocul cadrului de 1080 px."""
    src, dst = tmp_path / "in.mp4", tmp_path / "out.png"
    run = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    subprocess.run([*run, "-f", "lavfi", "-i", "color=c=black:s=1920x1080:r=30:d=0.2",
                    "-vf", f"drawbox=x={target - 1}:y=0:w=2:h=1080:color=white:t=fill", "-pix_fmt", "yuv420p", str(src)], check=True)
    subprocess.run([*run, "-i", str(src), "-vf", filter_chain(HD, origin), "-frames:v", "1", str(dst)], check=True)
    raw = subprocess.run([*run[:-1], "-i", str(dst), "-vf", "crop=1080:1:0:960,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    assert len(raw) == 1080
    bright = [i for i, v in enumerate(raw) if v > 128]
    assert bright and abs(sum(bright) / len(bright) - 540) <= 2
