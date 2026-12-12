from types import SimpleNamespace

from multivers_contracts import VariantType

from multivers_radar.classify import BATCH, Answer, Classifier, Item, by_rules, prompt


class FakeClaude:
    def __init__(self, labels=None, fail=False, stop="end_turn"):
        self.labels, self.fail, self.stop, self.calls = labels or {}, fail, stop, []
        self.messages = self

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("timeout")
        items = [Item(index=i, variant_type=label) for i, label in self.labels.items()]
        return SimpleNamespace(stop_reason=self.stop, parsed_output=Answer(items=items))


VIDEOS = [
    ("Noapte pe A2 (sped up)", ""),
    ("noapte pe a2 slowed + reverb 1 HOUR", ""),
    ("Noapte pe A2 – Bass Boosted", ""),
    ("Noapte pe A2 8D AUDIO", "folosește căști"),
]


def test_reguli_dupa_cuvinte():
    assert by_rules("Noapte pe A2 nightcore") == VariantType.sped_up
    assert by_rules("noapte pe a2 slowed + reverb") == VariantType.slowed_reverb
    assert by_rules("Noapte pe A2 - Bass Boosted") == VariantType.bass_boost
    assert by_rules("Noapte pe A2 (Karaoke Version)") == VariantType.karaoke
    assert by_rules("noapte pe a2 acapella") == VariantType.acapella
    assert by_rules("Noapte pe A2", "mashup cu Lipscani") == VariantType.mashup
    assert by_rules("Noapte pe A2 8D AUDIO") is None


def test_fara_cheie_folosește_regulile(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert Classifier().classify("Noapte pe A2", VIDEOS) == [
        VariantType.sped_up,
        VariantType.slowed_reverb,
        VariantType.bass_boost,
        None,
    ]


def test_claude_are_ultimul_cuvant():
    claude = FakeClaude({0: "sped_up", 1: "slowed_reverb", 2: "altceva", 3: "original"})
    out = Classifier(client=claude).classify("Noapte pe A2", VIDEOS)
    assert out == [VariantType.sped_up, VariantType.slowed_reverb, None, VariantType.original]
    assert claude.calls[0]["model"] == "claude-haiku-5-5"
    assert claude.calls[0]["output_format"] is Answer


def test_eroare_sau_refuz_pastreaza_regulile():
    for claude in (FakeClaude(fail=True), FakeClaude({0: "karaoke"}, stop="refusal")):
        assert Classifier(client=claude).classify("Noapte pe A2", VIDEOS[:1]) == [VariantType.sped_up]


def test_ignora_indecsii_din_afara_lotului():
    claude = FakeClaude({0: "karaoke", 99: "mashup"})
    assert Classifier(client=claude).classify("Noapte pe A2", VIDEOS[:1]) == [VariantType.karaoke]


def test_loturi_mari_se_impart():
    claude = FakeClaude()
    Classifier(client=claude).classify("x", [("t", "")] * (BATCH + 5))
    assert len(claude.calls) == 2
    assert f'"index": {BATCH}' in claude.calls[1]["messages"][0]["content"]


def test_prompt_taie_descrierile_lungi():
    text = prompt("Noapte pe A2", [("t", "a" * 2000)], 0)
    assert "a" * 500 in text and "a" * 501 not in text
