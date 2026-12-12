from datetime import datetime, timezone

import pytest
from multivers_contracts import Track

from app.services.claude import FALLBACK, CopyWriter, fallback_copy
from app.services.music import fit, keys_compatible


def track(**kw):
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    base = dict(id="trk_a", title="A", artist="B", master_key="tracks/trk_a/master.wav", created_at=t, updated_at=t)
    return Track(**(base | kw))


@pytest.mark.parametrize("vtype", list(FALLBACK))
def test_fallback_hooks_fit_on_screen(vtype):
    copy = fallback_copy(vtype, ["ro", "en", "es"])
    assert len(copy.hooks) == 3 and all(len(h.text) <= 60 for h in copy.hooks)


def test_writer_without_key_uses_fallback():
    out = CopyWriter(None, "claude-sonnet-5-5").write(track(), ["slowed_reverb"], ["ro"])
    assert out["slowed_reverb"].hooks[0].text == "când pui piesa pe repeat la 3 noaptea"


@pytest.mark.parametrize("a,b,ok", [
    ("Fa minor", "La♭ major", True),   # relative
    ("Fa minor", "Do minor", True),    # vecini pe roată
    ("Fa minor", "Mi major", False),
    ("Si major", "Mi major", True),    # 1B ↔ 12B, peste capăt
    ("Fa minor", None, False),
])
def test_key_compatibility(a, b, ok):
    assert keys_compatible(a, b) is ok


def test_fit_penalizes_big_tempo_changes():
    a = track(bpm=128, key="Fa minor")
    near = fit(a, track(id="trk_b", bpm=124, key="La♭ major"))
    far = fit(a, track(id="trk_c", bpm=100, key="La♭ major"))
    assert near.score_pct > far.score_pct
    assert near.b_tempo_change_pct == pytest.approx(3.2, abs=0.1)
