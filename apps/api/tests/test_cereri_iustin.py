"""Cererile lui Iustin din apps/web/README.md, „De vorbit cu Mihai”."""

from multivers_contracts import Variant

from conftest import upload


def _variante(client, ctx, tid, *types):
    client.post(f"/tracks/{tid}/variants", json={"types": list(types), "generate_clips": False})
    for v in ctx.store.list("variant", Variant, track_id=tid):
        ctx.store.put("variant", v.model_copy(update={"status": "ready"}))
    return {v.type: v for v in ctx.store.list("variant", Variant, track_id=tid)}


def test_1_aprobarea_nu_sterge_deciziile_vechi(empty):
    client, ctx, _ = empty
    tid = upload(client)["id"]
    v = _variante(client, ctx, tid, "sped_up", "slowed_reverb")
    a1 = client.post(f"/tracks/{tid}/approval").json()
    client.post(f"/approvals/{a1['token']}", json={"decisions": [{"variant_id": v["sped_up"].id, "decision": "approved"}]})
    assert ctx.store.get("variant", v["slowed_reverb"].id, Variant).approval == "pending"
    a2 = client.post(f"/tracks/{tid}/approval").json()
    assert {i["variant_type"]: i["decision"] for i in a2["items"]} == {"sped_up": "approved", "slowed_reverb": "pending"}
    client.post(f"/approvals/{a2['token']}", json={"decisions": [{"variant_id": v["slowed_reverb"].id, "decision": "approved"}]})
    assert ctx.store.get("variant", v["sped_up"].id, Variant).approval == "approved"  # nu revine în așteptare
    assert ctx.store.get("variant", v["slowed_reverb"].id, Variant).approval == "approved"


def test_2_aprobarea_curenta_a_piesei(empty):
    client, ctx, _ = empty
    tid = upload(client)["id"]
    assert client.get(f"/tracks/{tid}/approval").status_code == 404
    _variante(client, ctx, tid, "sped_up")
    client.post(f"/tracks/{tid}/approval")
    nou = client.post(f"/tracks/{tid}/approval").json()
    r = client.get(f"/tracks/{tid}/approval")
    assert r.status_code == 200 and r.json()["token"] == nou["token"]


def test_3_corectura_piesei_reface_isrc_si_titlurile(empty):
    client, ctx, _ = empty
    tid = upload(client, title="Titlu greșit")["id"]
    v = _variante(client, ctx, tid, "sped_up")["sped_up"]
    r = client.patch(f"/tracks/{tid}", json={"title": "Noapte pe A2", "isrc": "ro-b34-26-00100".upper()})
    assert r.status_code == 200 and r.json()["title"] == "Noapte pe A2"
    v = ctx.store.get("variant", v.id, Variant)
    assert v.title_at_distributor == "Noapte pe A2 (Sped Up)" and v.isrc == "RO-B34-26-00101"
    assert client.patch(f"/tracks/{tid}", json={"title": None}).status_code == 422
    assert client.patch(f"/tracks/{tid}", json={"isrc": "greșit"}).status_code == 422
    assert client.patch(f"/tracks/{tid}", json={"bpm": 120}).status_code == 422  # câmp necunoscut
    r = client.patch(f"/tracks/{tid}", json={"isrc": None})
    assert r.json()["isrc"] is None and ctx.store.get("variant", v.id, Variant).isrc is None


def test_8_fara_canvas_ramane_salvat(demo):
    client, _, _ = demo
    rel = client.get("/tracks/trk_noapte/release").json()
    item = next(i for i in rel["items"] if i["canvas_clip_id"])
    items = [{**i, "canvas_clip_id": None} if i["variant_id"] == item["variant_id"] else i for i in rel["items"]]
    assert client.patch("/tracks/trk_noapte/release", json={"items": items}).status_code == 200
    after = client.get("/tracks/trk_noapte/release").json()
    assert next(i for i in after["items"] if i["variant_id"] == item["variant_id"])["canvas_clip_id"] is None
    # o altă schimbare nu readuce clipul
    client.patch("/tracks/trk_noapte/release", json={"distributor": "Distribuitor"})
    again = client.get("/tracks/trk_noapte/release").json()
    assert next(i for i in again["items"] if i["variant_id"] == item["variant_id"])["canvas_clip_id"] is None
