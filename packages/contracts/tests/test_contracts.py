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
