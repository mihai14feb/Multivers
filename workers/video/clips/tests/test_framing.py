"""Încadrarea pe dovezi: fețe (date de test), mișcare și filmări sintetice făcute cu ffmpeg."""

import os
import subprocess

import numpy as np
import pytest

from multivers_clips import crop_filter
from multivers_clips.crop import geometry
from multivers_clips.cut import cut_video, probe_size
from multivers_clips.faces import Face, load, nms
from multivers_clips.framing import (COLOR_CAP, LOW_SIGNAL, MANUAL, NO_FIXED_CROP, NOT_NEEDED, OFF, OK, CropDecision,
                                     color_bonus, decide, decide_crop, face_subjects, manual_decision, skin_mask)

HD = geometry(1920, 1080)
SKIN = "0xE0A080"  # o nuanță de piele: Cb ≈ 101, Cr ≈ 163


def face(cx, width=0.06, score=0.95):
    return Face(cx - width / 2, 0.2, cx + width / 2, 0.2 + width * 1.3, score)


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


# ---- fețe -----------------------------------------------------------------------------------------------------------

def test_o_fata_in_stanga_cadrul_merge_pe_ea():
    d = decide(HD, [[face(0.1875)]] * 10)  # x = 360 din 1920
    assert (d.status, d.source, d.origin_x) == (OK, "faces", 100)
    assert d.interval is not None and d.interval[0] <= 100 <= d.interval[1]
    assert not d.needs_review and d.confidence >= 0.9


def test_o_fata_in_dreapta_si_la_mijloc():
    assert decide(HD, [[face(0.8125)]] * 10).origin_x == 2234  # x = 1560
    assert decide(HD, [[face(0.5)]] * 10).origin_x == 1166     # x = 960


def test_fata_de_la_margine_cadrul_se_opreste_la_marginea_filmarii():
    assert decide(HD, [[face(0.03)]] * 10).origin_x == 0
    assert decide(HD, [[face(0.97)]] * 10).origin_x == 2334


def test_doi_oameni_apropiati_incap_amandoi():
    d = decide(HD, [[face(0.42), face(0.56)]] * 10)
    left, right = d.origin_x / 3414, (d.origin_x + 1080) / 3414
    assert d.status == OK and left <= 0.42 - 0.045 and right >= 0.56 + 0.045  # fețele, cu loc în jur
    assert "TIGHT" in d.notes  # umerii amândurora nu încap în 31,6 % din lățime
    wide = decide(HD, [[face(0.45, 0.04), face(0.55, 0.04)]] * 10)
    assert wide.status == OK and wide.notes == () and wide.origin_x == 1166


def test_doi_oameni_departati_la_fel_de_importanti_nu_au_cadru_fix():
    d = decide(HD, [[face(0.15), face(0.85)]] * 10)
    assert (d.status, d.origin_x, d.needs_review, d.interval) == (NO_FIXED_CROP, 1166, True, None)


def test_principalul_clar_castiga_si_cere_verificare():
    # cel din stânga e mare și mereu în cadru; cel din dreapta e mai mic și lipsește din unele cadre
    frames = [[face(0.2, 0.12)] + ([face(0.85, 0.07)] if i % 5 else []) for i in range(10)]
    d = decide(HD, frames)
    assert d.status == OK and "SECONDARY_OUT" in d.notes and d.needs_review
    assert abs(d.center - 0.2) < 0.03
    assert "TIGHT" in d.notes  # prim-plan: umerii nu încap, fața da
    # un om din fundal, mic și rar, nu obligă cadrul și nu cere verificare
    extra = decide(HD, [[face(0.2, 0.12)] + ([face(0.85, 0.05)] if i % 2 else []) for i in range(10)])
    assert extra.status == OK and "SECONDARY_OUT" not in extra.notes and not extra.needs_review


def test_omul_care_traverseaza_tot_cadrul_nu_are_cadru_fix():
    frames = [[face(0.1 + 0.08 * i, 0.08)] for i in range(10)]
    assert decide(HD, frames).status == NO_FIXED_CROP


def test_o_fata_aparuta_in_doua_cadre_nu_e_dovada():
    frames = [[face(0.8)] if i < 2 else [] for i in range(10)]
    assert decide(HD, frames).status == LOW_SIGNAL


def test_fetele_mici_din_public_nu_conteaza():
    frames = [[face(0.1 + 0.05 * k, 0.012) for k in range(8)]] * 10
    assert decide(HD, frames).status == LOW_SIGNAL


def test_fara_fete_si_fara_cadre_ramane_mijlocul():
    d = decide(HD, [[]] * 10)
    assert (d.status, d.source, d.origin_x, d.confidence, d.needs_review) == (LOW_SIGNAL, "center", 1166, 0.0, False)


def test_nms_pastreaza_detectia_cea_mai_sigura():
    boxes = np.array([[0.1, 0.1, 0.2, 0.2], [0.11, 0.1, 0.21, 0.2], [0.6, 0.1, 0.7, 0.2]])
    assert nms(boxes, np.array([0.8, 0.9, 0.75])) == [1, 2]


def test_urmele_leaga_aceeasi_fata_din_cadre_diferite():
    subjects = face_subjects([[face(0.30 + 0.004 * i)] for i in range(10)])
    assert len(subjects) == 1 and subjects[0].presence == 1.0 and abs(subjects[0].cx - 0.318) < 0.01


# ---- corecția omului, moduri ----------------------------------------------------------------------------------------

def test_corectia_omului_bate_dovezile():
    d = manual_decision(HD, 0.8125)
    assert (d.status, d.source, d.origin_x, d.confidence) == (MANUAL, "manual", 2234, 1.0)
    assert "CLAMPED" in manual_decision(HD, 0.02).notes and manual_decision(HD, 0.02).origin_x == 0
    with pytest.raises(ValueError):
        manual_decision(HD, 1.2)


def test_hotararea_se_salveaza_si_se_reface():
    d = decide(HD, [[face(0.1875)]] * 10)
    again = CropDecision.from_dict(d.to_dict())
    assert again == d and d.to_dict()["filter"] == "scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:100:0,format=yuv420p"


def test_filmarea_verticala_nu_are_nevoie_de_incadrare():
    d = decide(geometry(1080, 1920), [[face(0.1)]] * 10)
    assert (d.status, d.origin_x) == (NOT_NEEDED, 0)
    assert crop_filter(1080, 1920, center_x=0.1).endswith("crop=1080:1920:0:0,format=yuv420p")


# ---- culoarea -------------------------------------------------------------------------------------------------------

def test_culoarea_pielii_adauga_cel_mult_5_la_suta():
    frames = np.zeros((4, 240, 320, 3), np.uint8)
    frames[:, :, 200:260] = (224, 160, 128)
    assert skin_mask(frames)[0, 0, 220] == 1
    assert 0 < color_bonus(frames, 0.55, 0.87) <= COLOR_CAP
    assert color_bonus(frames, 0.0, 0.3) == 0.0


def test_culoarea_singura_nu_muta_cadrul(tmp_path):
    # un „om” în culoarea pielii care stă nemișcat în dreapta: fără față și fără mișcare, rămâne mijlocul
    src = film(tmp_path / "static.mp4", ("900", 120, 120, 320, SKIN))
    d = decide_crop(src)
    assert (d.status, d.origin_x) == (LOW_SIGNAL, d.geometry.center_x)


def test_fundalul_in_culoarea_pielii_nu_pacaleste(tmp_path):
    assert decide_crop(film(tmp_path / "lemn.mp4", bg=SKIN)).status == LOW_SIGNAL


# ---- mișcarea -------------------------------------------------------------------------------------------------------

def test_miscarea_adunata_intr_un_loc_muta_cadrul_si_cere_verificare(tmp_path):
    src = film(tmp_path / "dreapta.mp4", ("900+25*sin(t*4)", 120, 120, 320, "0x3060ff"))
    d = decide_crop(src)
    assert (d.status, d.source, d.needs_review) == (OK, "motion", True)
    assert d.center == pytest.approx(0.75, abs=0.06)


def test_miscarea_imprastiata_peste_tot_ramane_la_mijloc(tmp_path):
    src = tmp_path / "peste_tot.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=3", "-pix_fmt", "yuv420p", str(src))
    d = decide_crop(src)
    assert (d.status, d.origin_x) == (LOW_SIGNAL, d.geometry.center_x)


def test_doua_miscari_departate_raman_la_mijloc(tmp_path):
    two = tmp_path / "doi.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=0x1a1a2a:s=1280x720:r=30:d=3",
           "-f", "lavfi", "-i", "color=c=0x30c060:s=140x360:r=30:d=3",
           "-f", "lavfi", "-i", "color=c=0x3060ff:s=120x200:r=30:d=3",
           "-filter_complex", "[0][1]overlay=x='160+60*sin(t*5)':y=100:eval=frame[a];"
                              "[a][2]overlay=x='1000+60*sin(t*6)':y=300:eval=frame",
           "-pix_fmt", "yuv420p", str(two))
    assert decide_crop(two).status == LOW_SIGNAL


def test_fara_nimic_ramane_mijlocul(tmp_path):
    d = decide_crop(film(tmp_path / "gol.mp4"))
    assert (d.status, d.center) == (LOW_SIGNAL, pytest.approx(0.5, abs=0.001))


def test_filmarea_care_nu_se_poate_citi_ramane_la_mijloc(tmp_path):
    bad = tmp_path / "stricat.mp4"
    bad.write_bytes(b"nu e un film")
    d = decide_crop(bad, size=(1920, 1080))
    assert d.status == LOW_SIGNAL and d.origin_x == 1166 and "READ_ERROR" in d.notes


# ---- tăierea întreagă -----------------------------------------------------------------------------------------------

def test_tot_clipul_e_taiat_pe_subiect(tmp_path):
    src = film(tmp_path / "dreapta.mp4", ("900+25*sin(t*4)", 120, 120, 320, "0x3060ff"))
    dst = tmp_path / "vertical.mp4"
    d = cut_video(src, dst, duration_sec=2.0)
    assert d.center == pytest.approx(0.75, abs=0.06) and probe_size(dst) == (1080, 1920)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", str(dst), "-frames:v", "1", "-vf", "scale=108:192",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frame = np.frombuffer(raw, np.uint8).reshape(192, 108, 3).astype(int)
    blue = np.nonzero((frame[..., 2] - frame[..., 0] > 80).any(axis=0))[0]
    assert blue.size > 0 and 20 < blue.mean() < 88  # dreptunghiul e în cadru, pe la mijloc


def test_fara_urmarire_si_cu_corectia_omului(tmp_path):
    src = film(tmp_path / "dreapta.mp4", ("900+25*sin(t*4)", 120, 120, 320, "0x3060ff"))
    off = cut_video(src, tmp_path / "v.mp4", duration_sec=1.0, follow_subject=False)
    assert (off.status, off.center) == (OFF, pytest.approx(0.5, abs=0.001))
    manual = cut_video(src, tmp_path / "m.mp4", duration_sec=1.0, manual_center=0.3)
    assert (manual.status, manual.center) == (MANUAL, pytest.approx(0.3, abs=0.002))
    locked = cut_video(src, tmp_path / "l.mp4", duration_sec=1.0, decision=manual)
    assert locked == manual


# ---- detectorul adevărat --------------------------------------------------------------------------------------------

def test_detectorul_porneste_si_nu_vede_fete_unde_nu_sunt():
    detector = load()
    if detector is None:
        pytest.skip("onnxruntime nu e instalat: încadrarea merge doar pe mișcare")
    assert detector.detect(np.zeros((240, 320, 3), np.uint8)) == []
    noise = np.random.default_rng(0).integers(0, 255, (240, 320, 3), dtype=np.uint8)
    assert detector.detect(noise) == []


@pytest.mark.skipif(not os.environ.get("MULTIVERS_PROBA_FETE"), reason="pune în MULTIVERS_PROBA_FETE o poză cu o față")
def test_detectorul_gaseste_o_fata_adevarata(tmp_path):
    """Poza nu stă în repo (e a unui om). Se pune pe un fundal 1920 × 1080, în stânga, și cadrul trebuie să o urmeze."""
    src = tmp_path / "fata.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=0x202830:s=1920x1080:r=30:d=4", "-loop", "1", "-i", os.environ["MULTIVERS_PROBA_FETE"],
           "-filter_complex", "[1]scale=512:512[f];[0][f]overlay=x=104:y=200:shortest=1", "-t", "4", "-pix_fmt", "yuv420p", str(src))
    d = decide_crop(src)
    assert (d.status, d.source) == (OK, "faces") and d.center < 0.3 and not d.needs_review


def test_miscarea_slaba_din_fundal_nu_strica_incadrarea_pe_subiectul_care_se_misca(tmp_path):
    # fundal care se schimbă încet peste tot + un dreptunghi care se mișcă în dreapta: 80 % din mișcare e la el
    src = tmp_path / "fundal_viu.mp4"
    ffmpeg("-f", "lavfi", "-i", "gradients=s=1280x720:c0=0x1a1a2a:c1=0x3a2a4a:d=4:r=30:seed=7",
           "-f", "lavfi", "-i", "color=c=0x30c060:s=130x340:r=30:d=4",
           "-filter_complex", "[0][1]overlay=x='870+60*sin(t*5)':y=180:eval=frame", "-pix_fmt", "yuv420p", str(src))
    d = decide_crop(src)
    assert (d.status, d.source) == (OK, "motion") and d.center == pytest.approx(0.73, abs=0.07) and d.needs_review
    assert d.evidence["motion"]["share"] >= 0.8


# ---- fețe mici și bucăți lungi --------------------------------------------------------------------------------------

class TileDetector:
    """Detector de probă: vede o „față” doar unde mijlocul bucății primite e luminos."""

    def detect(self, frame):
        if frame.shape != (240, 320, 3):
            raise ValueError(frame.shape)
        return [Face(0.45, 0.4, 0.55, 0.6, 0.9)] if frame[120, 160].mean() > 200 else []


def test_a_doua_trecere_aduce_fetele_mici_la_locul_lor_din_cadru(monkeypatch):
    from multivers_clips import faces as face_model
    from multivers_clips.framing import detect_small_faces

    monkeypatch.setattr(face_model, "load", lambda: TileDetector())
    frames = np.zeros((10, 480, 640, 3), np.uint8)
    frames[:, 236:244, 476:484] = 255  # mijlocul bucății care începe la (320, 120)
    found = detect_small_faces(frames)
    assert len(found) == 5 and all(len(f) == 1 for f in found)
    face = found[0][0]
    assert face.cx == pytest.approx(480 / 640, abs=0.002) and face.width == pytest.approx(32 / 640, abs=0.002)
    assert face.y0 == pytest.approx((120 + 0.4 * 240) / 480, abs=0.002)


def test_fetele_mici_se_cauta_doar_cand_prima_trecere_nu_gaseste_nimic(monkeypatch, tmp_path):
    from multivers_clips import framing

    src = film(tmp_path / "larg.mp4", size="1920x1080", d=2)
    calls = []
    monkeypatch.setattr(framing, "detect_faces", lambda frames: [[] for _ in range(len(frames))])
    monkeypatch.setattr(framing, "detect_small_faces", lambda frames: calls.append(1) or [[face(0.8, 0.018)]] * 5)
    d = decide_crop(src)
    assert calls and (d.status, d.source) == (OK, "faces") and "SMALL_FACES" in d.notes and d.evidence["fine_pass"]
    assert d.center == pytest.approx(0.8, abs=0.03)
    monkeypatch.setattr(framing, "detect_faces", lambda frames: [[face(0.2)] for _ in range(len(frames))])
    calls.clear()
    assert decide_crop(src).center == pytest.approx(0.2, abs=0.03) and not calls


@pytest.mark.parametrize("gop", [300, 30])
def test_bucata_lunga_nu_umple_memoria(tmp_path, gop):
    from multivers_clips.framing import sample_frames

    src = tmp_path / f"lung{gop}.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=80", "-g", str(gop), "-pix_fmt", "yuv420p", str(src))
    frames = sample_frames(src, max_frames=20)
    assert 15 <= len(frames) <= 20 and frames.shape[1:] == (480, 640, 3)
    assert len(sample_frames(src, 10, 5)) == 10  # bucată scurtă: 2 cadre pe secundă (sau toate cadrele-cheie)


@pytest.mark.skipif(not os.environ.get("MULTIVERS_PROBA_FETE"), reason="pune în MULTIVERS_PROBA_FETE o poză cu o față")
def test_detectorul_gaseste_o_fata_mica_intr_un_plan_larg(tmp_path):
    """Fața are cam 1,8 % din lățimea filmării: prima trecere n-o vede, a doua da."""
    src = tmp_path / "mic.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=0x202830:s=1920x1080:r=30:d=4", "-loop", "1", "-i", os.environ["MULTIVERS_PROBA_FETE"],
           "-filter_complex", "[1]scale=200:200[f];[0][f]overlay=x=1400:y=420:shortest=1", "-t", "4", "-pix_fmt", "yuv420p", str(src))
    d = decide_crop(src)
    assert (d.status, d.source) == (OK, "faces") and "SMALL_FACES" in d.notes and d.center > 0.7
