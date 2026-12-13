"""Datele de test trebuie să respecte contractul, iar contractul să refuze date greșite."""

import json
import sys
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import multivers_contracts as mc  # noqa: E402

MOCKS = ROOT / "mocks"

FILES = {
    "tracks.json": list[mc.TrackListItem],
    "track_noapte.json": mc.Track,
    "variants_noapte.json": list[mc.Variant],
    "clips_noapte.json": list[mc.Clip],
    "job_karaoke.json": mc.Job,
    "job_events.json": list[mc.JobEvent],
    "approval.json": mc.Approval,
    "radar.json": list[mc.RadarVideo],
    "goldmine.json": list[mc.GoldmineItem],
    "release_noapte.json": mc.Release,
    "mashup_fits.json": list[mc.MashupFit],
}


@pytest.mark.parametrize("name,shape", FILES.items())
def test_mock_respects_contract(name, shape):
    data = json.loads((MOCKS / name).read_text(encoding="utf-8"))
    TypeAdapter(shape).validate_python(data)


def test_every_mock_is_checked():
    on_disk = {p.name for p in MOCKS.glob("*.json")}
    assert on_disk == set(FILES)


def test_unknown_field_is_refused():
    with pytest.raises(ValidationError):
        mc.Hook(lang="ro", text="salut", culoare="verde")


def test_hook_longer_than_60_is_refused():
    with pytest.raises(ValidationError):
        mc.Hook(lang="ro", text="x" * 61)


def test_wrong_id_prefix_is_refused():
    with pytest.raises(ValidationError):
        mc.ApprovalDecisionIn(variant_id="trk_gresit", decision="approved")


def test_variant_params_limits():
    with pytest.raises(ValidationError):
        mc.VariantParams(tempo_pct=45)


def test_default_params_cover_generated_variants():
    for vtype in ["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke"]:
        assert mc.VariantType(vtype) in mc.DEFAULT_PARAMS


def test_isrc_formats():
    mc.TrackCreate(title="A", artist="B", isrc="RO-A12-26-00417")
    mc.TrackCreate(title="A", artist="B", isrc="ROA122600417")
    with pytest.raises(ValidationError):
        mc.TrackCreate(title="A", artist="B", isrc="RO-A12-26-0041")


# Datele reale ale prototipului public (apps/web cu NEXT_PUBLIC_DEMO_DATA=hackstage), exportate din API pe 13 dec.
HACKSTAGE = {
    "tracks.json": list[mc.TrackListItem],
    "variants.json": list[mc.Variant],
    "clips.json": list[mc.Clip],
    "radar.json": list[mc.RadarVideo],
    "goldmine.json": list[mc.GoldmineItem],
    "approval.json": mc.Approval,
    "release.json": mc.Release,
    "mashup_fits.json": list[mc.MashupFit],
}


@pytest.mark.parametrize("name,shape", HACKSTAGE.items())
def test_hackstage_snapshot_respects_contract(name, shape):
    data = json.loads((MOCKS / "hackstage" / name).read_text(encoding="utf-8"))
    TypeAdapter(shape).validate_python(data)


def test_hackstage_snapshot_is_complete():
    assert {p.name for p in (MOCKS / "hackstage").glob("*.json")} == set(HACKSTAGE)
    radar = json.loads((MOCKS / "hackstage" / "radar.json").read_text(encoding="utf-8"))
    assert len(radar) == 717
    # Bucățile ascultate de pe YouTube nu se publică.
    assert not any(v["has_clip"] for v in radar)
