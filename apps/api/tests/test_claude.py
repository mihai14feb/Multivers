"""Textele de la Claude: cererea are forma acceptată de model, iar răspunsul e verificat înainte de folosire."""

import json
from datetime import datetime, timezone
from types import SimpleNamespace

from multivers_contracts import Track

from app.services.claude import CopyWriter, fallback_copy, output_schema, parse_copies

TRACK = Track(id="trk_t", title="Noapte pe A2", artist="Artist Demo", bpm=128, key="La minor", master_key="tracks/trk_t/master.wav",
              created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))


class FakeMessages:
    def __init__(self, text: str, stop_reason: str = "end_turn"):
        self.text, self.stop_reason, self.kwargs = text, stop_reason, None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(stop_reason=self.stop_reason,
                               content=[SimpleNamespace(type="thinking", thinking="..."), SimpleNamespace(type="text", text=self.text)])


def writer(text: str, stop_reason: str = "end_turn") -> tuple[CopyWriter, FakeMessages]:
    w = CopyWriter(None, "claude-sonnet-5-5")
    fake = FakeMessages(text, stop_reason)
    w.client = SimpleNamespace(messages=fake)
    return w, fake


def clip(vtype="sped_up", ro="când prinzi verde pe tot bulevardul", en="green lights all the way down", **extra):
    return {"variant_type": vtype, "hooks": [{"lang": "ro", "text": ro}, {"lang": "en", "text": en}],
            "caption_cta": "sped up oficial · link în bio", "template_style": "versuri_pe_ecran", **extra}


def test_cererea_nu_forteaza_tool_si_cere_json_pe_schema():
    w, fake = writer(json.dumps({"clipuri": [clip()]}))
    out = w.write(TRACK, ["sped_up"], ["ro", "en"])
    assert "tool_choice" not in fake.kwargs and "tools" not in fake.kwargs  # claude-sonnet-5-5 le refuză pe cele forțate
    fmt = fake.kwargs["output_config"]["format"]
    assert fmt["type"] == "json_schema" and fmt["schema"] == output_schema(["ro", "en"])
    assert out["sped_up"].hooks[0].text == "când prinzi verde pe tot bulevardul"
    assert [h.lang for h in out["sped_up"].hooks] == ["ro", "en"]


def test_schema_e_stricta_si_fara_limite_de_lungime():
    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node.get("additionalProperties") is False
                assert set(node["required"]) == set(node["properties"])
            assert "maxLength" not in node and "minLength" not in node
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(output_schema(["ro", "en", "es"]))


def test_hook_prea_lung_sau_limba_lipsa_lasa_textul_de_rezerva():
    data = {"clipuri": [clip("sped_up", ro="x" * 61), clip("slowed_reverb"), {**clip("acapella"), "hooks": [{"lang": "ro", "text": "doar ro"}]}]}
    got = parse_copies(data, ["sped_up", "slowed_reverb", "acapella"], ["ro", "en"])
    assert set(got) == {"slowed_reverb"}
    w, _ = writer(json.dumps(data))
    out = w.write(TRACK, ["sped_up", "slowed_reverb", "acapella"], ["ro", "en"])
    assert out["sped_up"] == fallback_copy("sped_up", ["ro", "en"])
    assert out["slowed_reverb"].caption_cta == "sped up oficial · link în bio"


def test_valorile_cu_majuscule_sunt_acceptate():
    data = {"clipuri": [{**clip(), "variant_type": "SPED_UP", "template_style": "Hook_Mare"}]}
    got = parse_copies(data, ["sped_up"], ["ro", "en"])
    assert got["sped_up"].template_style == "hook_mare"


def test_raspuns_taiat_sau_stricat_nu_opreste_demo_ul():
    for text, stop in (('{"clipuri": [', "max_tokens"), ("nu e json", "end_turn"), ("{}", "refusal")):
        w, _ = writer(text, stop)
        assert w.write(TRACK, ["sped_up"], ["ro"]) == {"sped_up": fallback_copy("sped_up", ["ro"])}


def test_fara_cheie_nu_se_face_niciun_apel():
    assert CopyWriter(None, "claude-sonnet-5-5").write(TRACK, ["karaoke"], ["ro"]) == {"karaoke": fallback_copy("karaoke", ["ro"])}
