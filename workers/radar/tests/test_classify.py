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
    # loturile pleacă în paralel, fiecare cu indecșii lui de la 0
    assert sorted(c["messages"][0]["content"].count('"index"') for c in claude.calls) == [5, BATCH]


def test_prompt_taie_descrierile_lungi():
    text = prompt("Noapte pe A2", [("t", "a" * 2000)], 0)
    assert "a" * 500 in text and "a" * 501 not in text


def test_raspunsurile_se_tin_minte_intre_scanari():
    class Claude:
        calls = 0

        class messages:  # noqa: N801
            @staticmethod
            def parse(**kw):
                Claude.calls += 1
                from multivers_radar.classify import Answer, Item
                n = kw["messages"][0]["content"].count('"index"')
                return type("R", (), {"stop_reason": "end_turn", "parsed_output": Answer(items=[Item(index=i, variant_type="sped_up") for i in range(n)])})()

    memo: dict[str, str] = {}
    videos = [("Piesa sped up", ""), ("Piesa ceva", "")]
    assert Classifier(client=Claude).classify("Piesa", videos, memo=memo) == [VariantType.sped_up, VariantType.sped_up]
    assert Claude.calls == 1 and len(memo) == 2
    assert Classifier(client=Claude).classify("Piesa", videos, memo=memo) == [VariantType.sped_up, VariantType.sped_up]
    assert Claude.calls == 1  # a doua oară, fără Claude


def test_claude_primeste_si_artistul():
    claude = FakeClaude({0: "altceva"})
    out = Classifier(client=claude).classify("Rampampam", [("Natti Natasha x Becky G - Ram Pam Pam (slowed)", "")], artist="Minelli")
    assert out == [None]  # altă piesă cu titlu asemănător: Claude o scoate, deși regulile ar fi zis „slowed”
    assert "de Minelli" in claude.calls[0]["messages"][0]["content"] and "alt artist" in claude.calls[0]["system"]
