"""Planul cu blocări, verificarea fișierului exportat și unealta de Reels cap-coadă."""

import json
import os
import subprocess

import numpy as np
import pytest
import soundfile as sf

from multivers_clips import reels
from multivers_clips.moments import HIGHLIGHTS, SELECTED, Moment
from multivers_clips.plan import (FAILED, READY, REVIEW, SCHEMA_VERSION, Plan, PlanError, PlannedClip, clip_id, fingerprint,
                                  from_moments, load, merge_locked, save)
from multivers_clips.verify import INSTAGRAM_REELS, moov_first, verify_export

from sunete import SR, editorial_72, music


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


SOURCE = {"name": "a.mp4", "size": 10, "sha256_edges": "x"}


def plan_with(*ranges, mode=HIGHLIGHTS):
    return Plan(mode=mode, source=dict(SOURCE), clips=from_moments([Moment(a, b, "music") for a, b in ranges]))


# ---- planul -----------------------------------------------------------------------------------------------------------

def test_numele_clipului_vine_din_interval():
    assert clip_id(20, 38) == "c0002000-0003800" and clip_id(19.86, 37.98) == "c0001986-0003798"


def test_planul_se_salveaza_si_se_citeste_la_fel(tmp_path):
    plan = plan_with((0, 20), (20, 38))
    plan.clips[0].locks["crop"] = True
    save(plan, tmp_path / "plan.json")
    again = load(tmp_path / "plan.json")
    assert again == plan and again.schema_version == SCHEMA_VERSION and again.updated_at
    assert not (tmp_path / "plan.json.tmp").exists()
    assert load(tmp_path / "lipsa.json") is None


def test_intervalul_blocat_ramane_si_momentele_care_se_suprapun_cad():
    old = plan_with((23, 34), mode=SELECTED)
    old.clips[0].locks["range"] = True
    merged = merge_locked(old, plan_with((0, 20), (20, 38), (56, 72)))
    assert [(c.start, c.end) for c in merged.clips] == [(0, 20), (23, 34), (56, 72)]
    assert merged.clips[1].locks["range"] and "DROPPED_OVERLAPS_LOCKED:c0002000-0003800" in merged.notes


def test_cadrul_blocat_ramane_la_o_noua_analiza():
    old = plan_with((0, 20), (20, 38))
    old.clips[1].crop, old.clips[1].locks = {"origin_x": 2234, "status": "MANUAL"}, {"range": False, "crop": True}
    old.clips[0].crop = {"origin_x": 100, "status": "OK"}  # neblocat: se recalculează
    merged = merge_locked(old, plan_with((0, 20), (20, 38)))
    assert merged.clips[1].crop == {"origin_x": 2234, "status": "MANUAL"} and merged.clips[1].locks["crop"]
    assert merged.clips[0].crop is None


def test_planul_altei_inregistrari_sau_altei_versiuni_e_refuzat(tmp_path):
    other = plan_with((0, 20))
    other.source["size"] = 11
    with pytest.raises(PlanError, match="altă înregistrare"):
        merge_locked(other, plan_with((0, 20)))
    future = plan_with((0, 20))
    future.schema_version = 2
    with pytest.raises(PlanError, match="versiunea 2"):
        merge_locked(future, plan_with((0, 20)))
    (tmp_path / "v9.json").write_text(json.dumps({"schema_version": 9, "mode": "x", "source": {}}), encoding="utf-8")
    with pytest.raises(PlanError, match="versiunea 9"):
        load(tmp_path / "v9.json")
    (tmp_path / "stricat.json").write_text("{nu e json", encoding="utf-8")
    with pytest.raises(PlanError, match="nu se poate citi"):
        load(tmp_path / "stricat.json")
    with pytest.raises(PlanError, match="nu e în plan"):
        plan_with((0, 20)).clip("c1")


def test_amprenta_se_schimba_cu_continutul(tmp_path):
    a, b = tmp_path / "a.bin", tmp_path / "b.bin"
    a.write_bytes(b"x" * 5000)
    b.write_bytes(b"x" * 4999 + b"y")
    assert fingerprint(a)["sha256_edges"] != fingerprint(b)["sha256_edges"] and fingerprint(a)["size"] == 5000
    assert fingerprint(a) == fingerprint(a)


# ---- verificarea exportului ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def recording(tmp_path_factory):
    """O înregistrare mică (640 × 360, 12 s) cu muzică și un dreptunghi care se mișcă în dreapta."""
    root = tmp_path_factory.mktemp("inregistrare")
    sf.write(root / "sunet.wav", music(12), SR)
    ffmpeg("-f", "lavfi", "-i", "color=c=0x1a1a2a:s=640x360:r=30:d=12", "-f", "lavfi", "-i", "color=c=0x3060ff:s=60x160:r=30:d=12",
           "-i", str(root / "sunet.wav"), "-filter_complex", "[0][1]overlay=x='450+12*sin(t*4)':y=60:eval=frame",
           "-c:a", "aac", "-pix_fmt", "yuv420p", "-shortest", str(root / "in.mp4"))
    return root / "in.mp4"


@pytest.fixture(scope="module")
def good(recording, tmp_path_factory):
    out = tmp_path_factory.mktemp("export") / "bun.mp4"
    clip = PlannedClip(id="c1", start=2.0, end=5.2, crop=reels.decide_crop(recording, 2.0, 3.2).to_dict())
    reels.render(recording, clip, out)
    return out


def names(result):
    return {c.name for c in result.problems}


def test_exportul_bun_e_ready(good):
    result = verify_export(good, expected_sec=3.2)
    assert result.status == READY and result.problems == [] and result.profile == "instagram_reels"
    assert moov_first(good) and result.to_dict()["checks"][0]["name"] == "readable"


def test_alta_marime_si_fara_sunet_sunt_failed(good, tmp_path):
    small, mute = tmp_path / "mic.mp4", tmp_path / "mut.mp4"
    ffmpeg("-i", str(good), "-vf", "scale=540:960", "-c:a", "copy", "-movflags", "+faststart", str(small))
    ffmpeg("-i", str(good), "-an", "-c:v", "copy", "-movflags", "+faststart", str(mute))
    assert verify_export(small).status == FAILED and "size" in names(verify_export(small))
    assert verify_export(mute).status == FAILED and "audio_stream" in names(verify_export(mute))


def test_fisierul_rupt_sau_gol_e_failed(good, tmp_path):
    cut, empty = tmp_path / "rupt.mp4", tmp_path / "gol.mp4"
    cut.write_bytes(good.read_bytes()[: good.stat().st_size // 3])
    empty.write_bytes(b"")
    assert verify_export(cut).status == FAILED
    assert names(verify_export(empty)) == {"readable"} and verify_export(tmp_path / "lipsa.mp4").status == FAILED


def test_fara_faststart_sau_cu_alta_durata_e_de_verificat(good, tmp_path):
    slow = tmp_path / "fara_faststart.mp4"
    ffmpeg("-i", str(good), "-c", "copy", "-movflags", "-faststart", str(slow))  # indexul la sfârșitul fișierului
    result = verify_export(slow, expected_sec=3.2)
    assert result.status == REVIEW and names(result) == {"faststart"}
    assert names(verify_export(good, expected_sec=3.4)) == {"duration_exact"}
    assert verify_export(good, expected_sec=6.0).status == FAILED


def test_intervalul_intreg_de_culoare_e_de_verificat_iar_alt_esantionaj_e_failed(good, tmp_path):
    full, wide = tmp_path / "full.mp4", tmp_path / "444.mp4"
    ffmpeg("-i", str(good), "-pix_fmt", "yuvj420p", "-color_range", "pc", "-c:a", "copy", "-movflags", "+faststart", str(full))
    ffmpeg("-i", str(good), "-pix_fmt", "yuv444p", "-c:a", "copy", "-movflags", "+faststart", str(wide))
    assert verify_export(full).status == REVIEW and names(verify_export(full)) == {"limited_range"}
    assert verify_export(wide).status == FAILED and "chroma_420" in names(verify_export(wide))


def test_cadrele_negre_si_clipul_prea_scurt(tmp_path):
    black, short = tmp_path / "negru.mp4", tmp_path / "scurt.mp4"
    common = ["-f", "lavfi", "-i", "sine=f=220:r=48000", "-ac", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
              "-movflags", "+faststart", "-shortest"]
    ffmpeg("-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=4", *common, "-t", "4", str(black))
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=2", *common, "-t", "2", str(short))
    assert "not_black" in names(verify_export(black)) and verify_export(black).status == REVIEW
    assert "duration_min" in names(verify_export(short)) and verify_export(short).status == FAILED
    assert INSTAGRAM_REELS.min_sec == 3.0 and (INSTAGRAM_REELS.width, INSTAGRAM_REELS.height, INSTAGRAM_REELS.fps) == (1080, 1920, 30.0)


# ---- unealta de Reels, cap-coadă ------------------------------------------------------------------------------------------

def test_reel_din_interval_cu_cadru_corectat_si_blocat(recording, tmp_path, capsys):
    out = tmp_path / "reels"
    assert reels.run([str(recording), "--mod", "interval", "--de-la", "2", "--pana-la", "5.5", "--iesire", str(out)]) == 0
    plan = load(out / "plan.json")
    clip = plan.clips[0]
    assert (clip.start, clip.end, clip.status) == (2.0, 5.5, REVIEW)  # intervalul rămâne al omului; e în mijlocul piesei
    assert clip.crop["source"] == "motion" and clip.crop["center"] == pytest.approx(0.75, abs=0.06)
    assert (out / clip.output).is_file() and (out / clip.output.replace(".mp4", ".jpg")).stat().st_size > 2000
    assert clip.verification["status"] == READY
    report = json.loads((out / "raport.json").read_text(encoding="utf-8"))
    assert report["clips"][0]["warnings"] == ["START_INSIDE_MOMENT", "END_INSIDE_MOMENT"]

    # corecția omului, blocată: rămâne și la următoarea rulare, fără --centru
    args = [str(recording), "--mod", "interval", "--de-la", "2", "--pana-la", "5.5", "--iesire", str(out), "--doar-plan"]
    assert reels.run([*args, "--centru", "0.3", "--blocheaza", "tot"]) == 0
    assert reels.run(args) == 0
    locked = load(out / "plan.json").clips[0]
    assert locked.crop["status"] == "MANUAL" and locked.crop["center"] == pytest.approx(0.3, abs=0.002)
    assert locked.locks == {"range": True, "crop": True}
    capsys.readouterr()


def test_mesaje_clare_cand_lipseste_inregistrarea_sau_intervalul(recording, tmp_path, capsys):
    assert reels.run([str(tmp_path / "lipsa.mp4")]) == 2
    assert reels.run([str(recording), "--mod", "interval", "--iesire", str(tmp_path / "o")]) == 2
    assert reels.run([str(recording), "--mod", "interval", "--de-la", "5", "--pana-la", "40", "--iesire", str(tmp_path / "o")]) == 2
    err = capsys.readouterr().err
    assert "Nu găsesc înregistrarea" in err and "început" in err and "12.0" in err


@pytest.mark.skipif(not os.environ.get("MULTIVERS_E2E"), reason="randează 54 s de video: rulează cu MULTIVERS_E2E=1")
def test_proba_de_72_de_secunde_cap_coada(tmp_path, capsys):
    src = tmp_path / "ed72.mp4"
    sf.write(tmp_path / "ed72.wav", editorial_72(), SR)
    ffmpeg("-f", "lavfi", "-i", "color=c=0x1a1a2a:s=640x360:r=30:d=72", "-i", str(tmp_path / "ed72.wav"),
           "-c:a", "aac", "-pix_fmt", "yuv420p", "-shortest", str(src))
    for mode, expected in (("momente", [(0, 20), (20, 38), (56, 72)]), ("capitole", [(0, 20), (20, 56), (56, 72)])):
        out = tmp_path / mode
        assert reels.run([str(src), "--mod", mode, "--iesire", str(out)]) == 0
        clips = load(out / "plan.json").clips
        assert [(round(c.start), round(c.end)) for c in clips] == expected
        assert all(c.status == READY and c.crop["status"] == "LOW_SIGNAL" for c in clips)
    capsys.readouterr()
