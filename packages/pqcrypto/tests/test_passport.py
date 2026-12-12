import base64
import copy
import json

import pytest

from multivers_pqcrypto import keys, passport, sign

INFO = {"track_id": "trk_noapte", "track_title": "Noapte pe A2", "variant_id": "var_noapte_sped_up", "variant_type": "sped_up",
        "title": "Noapte pe A2 (Sped Up)", "isrc": "RO-A12-26-00418", "release_id": "rel_noapte"}
AUDIO = b"RIFF" + bytes(range(256)) * 8


def approval(decision="approved", variant_id="var_noapte_sped_up", track_id="trk_noapte"):
    message = json.dumps({"token": "apv_" + "a" * 32, "track_id": track_id, "items": [{"variant_id": variant_id, "decision": decision}],
                          "submitted_at": "2026-12-12T18:00:00+00:00"}, sort_keys=True, separators=(",", ":")).encode()
    signature, key_id = sign.sign(message)
    return {"token": "apv_" + "a" * 32, "message": base64.b64encode(message).decode(),
            "signature": base64.b64encode(signature).decode(), "key_id": key_id}


@pytest.fixture
def psp():
    return passport.issue(INFO, AUDIO, approval(), manifest=b"{}")


def failed(verdict):
    return [label for label, ok, _ in verdict.checks if not ok]


def test_valid_passport(psp):
    v = passport.verify(psp, AUDIO)
    assert v.ok, v.checks
    assert psp["id"].startswith("psp_") and psp["key_id"].startswith("mldsa65:")
    assert len(v.checks) == 6


def test_survives_json_roundtrip(psp):
    assert passport.verify(json.loads(json.dumps(psp)), AUDIO).ok


@pytest.mark.parametrize("field,value", [("variant_type", "original"), ("isrc", "RO-XXX-26-00001"), ("title", "Altceva"),
                                         ("audio_sha256", "0" * 64), ("issued_at", "2030-01-01T00:00:00+00:00")])
def test_tampered_field_fails(psp, field, value):
    psp[field] = value
    assert "Semnătura pașaportului (ML-DSA-65)" in failed(passport.verify(psp))


def test_tampered_audio_fails(psp):
    v = passport.verify(psp, AUDIO[:-1] + b"\x00")
    assert failed(v) == ["Fișierul audio"]


def test_tampered_signature_fails(psp):
    sig = bytearray(base64.b64decode(psp["signature"]))
    sig[100] ^= 1
    psp["signature"] = base64.b64encode(bytes(sig)).decode()
    assert not passport.verify(psp, AUDIO).ok


def test_other_key_fails(psp):
    other = keys.generate()
    v = passport.verify(psp, AUDIO, trusted=sign.public_key(other))
    assert "Cheia label-ului" in failed(v) and not v.ok


def test_forged_by_other_key_fails():
    other = keys.generate()
    forged = passport.issue(INFO, AUDIO, approval(), key=other)
    assert not passport.verify(forged, AUDIO).ok


@pytest.mark.parametrize("kwargs", [{"decision": "rejected"}, {"variant_id": "var_noapte_karaoke"}, {"track_id": "trk_alta"}])
def test_not_approved_fails(kwargs):
    psp = passport.issue(INFO, AUDIO, approval(**kwargs))
    assert failed(passport.verify(psp, AUDIO)) == ["Aprobată de artist"]


def test_tampered_approval_fails(psp):
    a = copy.deepcopy(psp)
    msg = json.loads(base64.b64decode(a["approval"]["message"]))
    msg["items"][0]["decision"] = "approved"
    msg["submitted_at"] = "2026-12-13T00:00:00+00:00"
    a["approval"]["message"] = base64.b64encode(json.dumps(msg).encode()).decode()
    assert {"Semnătura aprobării (ML-DSA-65)", "Semnătura pașaportului (ML-DSA-65)"} <= set(failed(passport.verify(a)))


@pytest.mark.parametrize("broken", [{}, {"format": "altul"}, {"format": passport.FORMAT}, {"format": passport.FORMAT, "public_key": "%%"}])
def test_broken_structure_fails(broken):
    assert not passport.verify(broken).ok


def test_missing_info_refused():
    with pytest.raises(ValueError, match="isrc"):
        passport.issue({**INFO, "isrc": None}, AUDIO, approval())
