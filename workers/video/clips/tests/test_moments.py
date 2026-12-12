"""Linia de timp și cele trei moduri, pe proba editorială de 72 s (ca date și ca sunet)."""

import pytest

from multivers_clips.moments import CHAPTERS, HIGHLIGHTS, SELECTED, chapters, highlights, plan_moments, selected_range
from multivers_clips.timeline import MUSIC, SILENCE, SPEECH, UNCERTAIN, Boundary, Span, Timeline, pauses, refine_boundary, timeline_from_audio

from sunete import SR, editorial_72, music, silence, speechlike
import numpy as np


def editorial() -> Timeline:
    """Proba de 72 s, ca dovezi: vorbire 0–20, o piesă 20–56 cu partea tare până la 38, vorbire 56–72."""
    return Timeline(
        duration=72.0,
        spans=[Span(0, 20, SPEECH, 0.85), Span(20, 56, MUSIC, 0.85), Span(56, 72, SPEECH, 0.85)],
        boundaries=[Boundary(20, "class", 1.0), Boundary(38, "section", 0.6), Boundary(56, "class", 1.0)],
        levels=[(0, 20, 0.5), (20, 38, 0.9), (38, 56, 0.5), (56, 72, 0.5)],
    )


def ranges(moments):
    return [(m.start, m.end) for m in moments]


def test_momentele_bune_din_proba_de_72_de_secunde():
    found = highlights(editorial())
    assert ranges(found) == [(0, 20), (20, 38), (56, 72)]
    assert [m.reasons for m in found] == [("WHOLE_CHAPTER",), ("BETWEEN_BOUNDARIES",), ("WHOLE_CHAPTER",)]
    assert not any(m.warnings for m in found)


def test_capitolele_din_proba_de_72_de_secunde():
    assert ranges(chapters(editorial())) == [(0, 20), (20, 56), (56, 72)]


def test_intervalul_ales_de_om_ramane_neschimbat_cu_avertisment():
    moment = selected_range(editorial(), 23, 34)
    assert (moment.start, moment.end, moment.kind) == (23, 34, MUSIC)
    assert moment.warnings == ("START_INSIDE_MOMENT", "END_INSIDE_MOMENT") and moment.needs_review


def test_intervalul_pus_pe_limite_nu_are_avertismente():
    assert selected_range(editorial(), 20, 38).warnings == ()
    assert selected_range(editorial(), 0, 20.2).warnings == ()
    assert "CROSSES_CLASS_CHANGE" in selected_range(editorial(), 10, 38).warnings
    assert "SHORT" in selected_range(editorial(), 20, 22).warnings


def test_intervalul_gresit_e_refuzat_cu_mesaj():
    with pytest.raises(ValueError, match="72.00 s"):
        selected_range(editorial(), 60, 80)
    with pytest.raises(ValueError):
        selected_range(editorial(), 30, 20)
    with pytest.raises(ValueError, match="început"):
        plan_moments(editorial(), SELECTED)
    with pytest.raises(ValueError, match="Mod necunoscut"):
        plan_moments(editorial(), "altceva")


def test_aceleasi_rezultate_prin_plan_moments():
    assert ranges(plan_moments(editorial(), HIGHLIGHTS)) == [(0, 20), (20, 38), (56, 72)]
    assert ranges(plan_moments(editorial(), CHAPTERS)) == [(0, 20), (20, 56), (56, 72)]
    assert ranges(plan_moments(editorial(), SELECTED, 23, 34)) == [(23, 34)]


def test_limita_de_momente_pastreaza_cele_mai_bune_in_ordinea_timpului():
    assert ranges(highlights(editorial(), limit=2)) == [(0, 20), (20, 38)]
    assert ranges(highlights(editorial(), limit=1)) == [(20, 38)]


def test_fara_limita_potrivita_fereastra_cea_mai_tare_cere_verificare():
    tl = editorial()
    tl.boundaries = [b for b in tl.boundaries if b.kind == "class"]
    middle = highlights(tl)[1]
    assert (middle.start, middle.end) == (20, 40) and middle.reasons == ("LOUDEST_WINDOW",)
    assert middle.warnings == ("END_INSIDE_MOMENT",)


def test_ce_nu_e_clar_nu_se_alege_singur():
    tl = Timeline(40.0, [Span(0, 20, UNCERTAIN, 0.4), Span(20, 40, MUSIC, 0.8)], [Boundary(20, "class", 1.0)],
                  [(0, 20, 0.9), (20, 40, 0.5)])
    assert ranges(highlights(tl)) == [(20, 40)]
    assert chapters(tl)[0].warnings == ("UNCERTAIN",)
    assert "UNCERTAIN" in selected_range(tl, 5, 15).warnings


def test_linistea_lunga_nu_e_capitol_si_bucatile_scurte_se_lipesc():
    tl = Timeline(60.0, [Span(0, 20, SPEECH, 0.8), Span(20, 30, SILENCE, 0.9), Span(30, 34, UNCERTAIN, 0.4), Span(34, 60, MUSIC, 0.8)],
                  [Boundary(20, "class"), Boundary(30, "class"), Boundary(34, "class")], [(0, 60, 0.5)])
    assert [(m.start, m.end, m.kind) for m in chapters(tl)] == [(0, 20, SPEECH), (30, 60, MUSIC)]


# ---- din sunet --------------------------------------------------------------------------------------------------------

def test_vorbirea_si_muzica_se_deosebesc_dupa_sunet():
    assert [s.kind for s in timeline_from_audio(speechlike(20, 1)).spans] == [SPEECH]
    assert [s.kind for s in timeline_from_audio(music(18)).spans] == [MUSIC]
    assert timeline_from_audio(np.zeros(0, np.float32), 5.0).notes == ["NO_AUDIO"]


def test_proba_de_72_de_secunde_din_sunet():
    tl = timeline_from_audio(editorial_72())
    assert [s.kind for s in tl.spans] == [SPEECH, MUSIC, SPEECH] and "NO_TRANSCRIPT" in tl.notes
    for found, expected in ((highlights(tl), [(0, 20), (20, 38), (56, 72)]), (chapters(tl), [(0, 20), (20, 56), (56, 72)])):
        assert len(found) == len(expected)
        for moment, (start, end) in zip(found, expected):
            assert moment.start == pytest.approx(start, abs=0.3) and moment.end == pytest.approx(end, abs=0.3)
    manual = selected_range(tl, 23, 34)
    assert (manual.start, manual.end) == (23, 34) and "START_INSIDE_MOMENT" in manual.warnings


def test_momentul_incepe_inaintea_primului_sunet_si_dupa_coada_celui_dinainte():
    # vorbire până la 19,6 s, pauză, muzica pornește la 20,0 s: limita e în pauză, cu puțin înainte de primul beat
    tl = timeline_from_audio(editorial_72())
    first = next(b for b in tl.boundaries if b.kind == "class")
    assert 19.6 + 0.2 <= first.time <= 20.0 and first.strength == 1.0


def test_pauzele_si_mutarea_limitei():
    silent = np.array([False] * 100 + [True] * 50 + [False] * 100 + [True] * 10 + [False] * 40)
    assert pauses(silent) == [(1.0, 1.5)]
    assert refine_boundary(1.9, [(1.0, 1.5)], np.ones(300)) == (1.38, 1.0)  # 0,12 s înaintea sunetului următor
    y = np.concatenate([music(6), silence(0.05), music(6, seed=3)])
    time, strength = refine_boundary(6.3, [], np.abs(y[::160]))
    assert strength == 0.7 and abs(time - 6.3) <= 0.8  # fără pauză: pe un atac, cu tărie mai mică


def test_linia_de_timp_se_salveaza_si_se_reface():
    tl = editorial()
    assert Timeline.from_dict(tl.to_dict()) == tl
    assert tl.energy(20, 56) == pytest.approx(0.7) and tl.energy(80, 90) == 0.0
    assert SR == 16000


def test_taieturile_de_montaj_din_imagine(tmp_path):
    import subprocess

    from multivers_clips.timeline import build_timeline, scene_boundaries

    src = tmp_path / "doua_cadre.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x101020:s=320x180:r=30:d=3",
                    "-f", "lavfi", "-i", "color=c=0xe0e0d0:s=320x180:r=30:d=3", "-filter_complex", "[0][1]concat=n=2:v=1:a=0",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    cuts, note = scene_boundaries(src, 6.0)
    assert note is None and len(cuts) == 1 and cuts[0].kind == "scene" and cuts[0].time == pytest.approx(3.0, abs=0.5)
    timeline = build_timeline(src)  # fără sunet: totul e „nesigur”, dar tăietura din imagine rămâne
    assert "NO_AUDIO" in timeline.notes and [b.kind for b in timeline.boundaries] == ["scene"]
    assert scene_boundaries(tmp_path / "lipsa.mp4", 6.0) == ([], "NO_PICTURE")
