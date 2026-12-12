import base64
import json

import pytest

from multivers_radar import protectie


@pytest.fixture(autouse=True)
def cheie(tmp_path, monkeypatch):
    pq = pytest.importorskip("multivers_pqcrypto.keys")
    monkeypatch.setenv(pq.ENV, str(tmp_path / "cheie"))
    pq._cached.cache_clear()
    yield
    pq._cached.cache_clear()


def test_demo_scrie_raportul_complet(tmp_path):
    r = json.loads(protectie.demo(tmp_path / "r.json").read_text(encoding="utf-8"))
    assert r["demo"] and r["artist"] == "Artist Demo"
    assert r["signature"]["verified"] and r["signature"]["algorithm"] == "ML-DSA-65"
    assert {c["verdict"] for c in r["clones"]} == {"clona", "suspect"}
    noapte = r["samples"]["trk_noapte"]["items"]
    assert [s["licensed"] for s in noapte] == [False, True]


def test_catalogul_semnat_se_verifica_si_nu_poate_fi_schimbat():
    from multivers_pqcrypto import sign
    s = protectie.sign_catalog("A", [{"id": "trk_a", "title": "Piesa"}])
    msg, sig = base64.b64decode(s["message"]), base64.b64decode(s["signature"])
    assert sign.verify(msg, sig, s["key_id"])
    assert not sign.verify(msg.replace(b"Piesa", b"Piesx"), sig, s["key_id"])


def test_raport_lipsa_e_gol(tmp_path):
    assert protectie.load(tmp_path / "nu.json") == {"samples": {}}


def test_sample_uri_pastreaza_alte_piese():
    r = protectie.check_samples({"samples": {"trk_b": {"items": []}}}, "trk_a", [1] * 10, [])
    assert set(r["samples"]) == {"trk_a", "trk_b"} and r["samples"]["trk_a"]["items"] == []


def test_licenta_semnata_marcheaza_fragmentul():
    from multivers_pqcrypto import sign
    item = {"ref_id": "r", "title": "T", "artist": "A", "start_sec": 1.0, "end_sec": 9.0, "licensed": False}
    r = protectie.license_sample({"samples": {"trk_a": {"items": [item, {**item, "ref_id": "x"}]}}}, "trk_a", "r", "Casa de discuri")
    a, b = r["samples"]["trk_a"]["items"]
    assert a["licensed"] and not b["licensed"] and a["license"]["by"] == "Casa de discuri" and a["license"]["verified"]
    body = {k: v for k, v in a["license"].items() if k not in ("key_id", "signature", "verified")}
    assert sign.verify(protectie.canonical(body), base64.b64decode(a["license"]["signature"]), a["license"]["key_id"])


def test_licenta_pentru_fragment_inexistent():
    with pytest.raises(ValueError):
        protectie.license_sample({"samples": {}}, "trk_a", "r", "Artistul")
