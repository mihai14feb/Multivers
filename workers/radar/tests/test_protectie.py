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


def test_decizia_pe_clona_e_semnata_si_se_poate_schimba():
    from multivers_pqcrypto import sign
    r = {"artist": "A", "clones": [{"youtube_id": "v1", "url": "u", "title": "T", "channel": "@c"}]}
    protectie.decide_clone(r, "v1", "eliminare", "Casa de discuri")
    d = r["clones"][0]["decision"]
    body = {k: v for k, v in d.items() if k not in ("key_id", "signature", "verified")}
    assert d["action"] == "eliminare" and d["verified"]
    assert sign.verify(protectie.canonical(body), base64.b64decode(d["signature"]), d["key_id"])
    protectie.decide_clone(r, "v1", "licenta", "Artistul")
    assert r["clones"][0]["decision"]["action"] == "licenta" and r["clones"][0]["decision"]["by"] == "Artistul"


def test_decizie_gresita():
    with pytest.raises(ValueError):
        protectie.decide_clone({"clones": []}, "v1", "licenta", "Artistul")
    with pytest.raises(ValueError):
        protectie.decide_clone({"clones": [{"youtube_id": "v1"}]}, "v1", "sterge", "Artistul")


def test_istoricul_cazului_nou_trimis_rezolvat():
    r = {"clones": [{"youtube_id": "v1", "url": "u", "title": "T", "channel": "@c"}]}
    with pytest.raises(ValueError):
        protectie.decide_clone(r, "v1", "rezolvat", "Artistul")
    protectie.decide_clone(r, "v1", "eliminare", "Casa de discuri")
    assert r["clones"][0]["status"] == "trimis"
    protectie.decide_clone(r, "v1", "rezolvat", "Casa de discuri")
    c = r["clones"][0]
    assert c["status"] == "rezolvat" and c["decision"]["action"] == "eliminare"
    assert [h["action"] for h in c["history"]] == ["eliminare", "rezolvat"] and all(h["verified"] for h in c["history"])
