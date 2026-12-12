"""Raportarea progresului: ce scrie un worker în Redis și ce citește API-ul."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import multivers_contracts as mc  # noqa: E402

fakeredis = pytest.importorskip("fakeredis")


def test_report_writes_hash_and_publishes_event():
    r = fakeredis.FakeRedis()
    pubsub = r.pubsub()
    pubsub.subscribe(mc.job_channel("job_1"))
    pubsub.get_message(timeout=1)  # confirmarea abonării

    variant_json = {"id": "var_1"}
    mc.report(r, "job_1", status="running", progress=140, step="Separare piste")
    mc.report(r, "job_1", status="done", progress=100, result=mc.JobResult(kind="variant", data=variant_json))

    state = mc.parse_state(r.hgetall(mc.job_key("job_1")))
    assert state["status"] == "done" and state["progress"] == 100
    assert state["step"] is None  # pasul gol devine None
    assert state["result"] == {"kind": "variant", "data": variant_json}

    first = json.loads(pubsub.get_message(timeout=1)["data"])
    assert first["progress"] == 100 and first["step"] == "Separare piste"  # limitat la 100


def test_manifest_bytes_are_stable():
    release = mc.Release.model_validate(json.loads((ROOT / "mocks" / "release_noapte.json").read_text(encoding="utf-8")))
    shuffled = release.model_copy(update={"checklist": list(reversed(release.checklist))})
    assert mc.manifest_bytes(release) == mc.manifest_bytes(shuffled)  # lista de verificat nu intră în semnătură


def test_every_job_kind_has_a_queue():
    assert set(mc.JOB_FUNCTIONS) == set(mc.JobKind)
