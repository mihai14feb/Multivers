import json

import pytest

from multivers_radar import asculta, audio
from multivers_radar.audio import Heard, Target, load_scores, second_start
from multivers_radar.match import fingerprint
from multivers_radar.speed import Reference
from test_audio import fake_fetch, needs_chromaprint, piese  # noqa: F401

pytestmark = pytest.mark.descarcari


class FakeApi:
    def __init__(self, videos):
        self.videos, self.scans = videos, 0

    def __call__(self, base, path, method="GET"):
        if method == "POST":
            self.scans += 1
            return {"id": f"job_{self.scans}"}
        if path.startswith("/radar"):
            return self.videos
        return {"id": "trk_x", "title": "Piesa", "artist": "Artist", "duration_sec": 90.0, "master_key": "k"}


def video(i, duration=40.0):
    return {"youtube_id": i, "title": f"Piesa {i}", "duration_sec": duration, "match_pct": 50, "views": 1}


def test_a_doua_bucata_vine_din_alt_loc():
    assert second_start(200) == 110
    assert second_start(80) == 50
    assert second_start(45) == 15
    assert second_start(40) is None
    assert second_start(None) == 90


def test_nesigur_se_asculta_si_a_doua_bucata(tmp_path, monkeypatch):
    asked = []

    def fetch(youtube_id, start, folder, timeout):
        asked.append(start)
        folder.mkdir(parents=True, exist_ok=True)
        (path := folder / f"{youtube_id}.wav").write_bytes(b"x")
        return path

    monkeypatch.setattr(audio, "score_piece", lambda refs, path, sp: Heard.of(80 if "a-doua" in str(path) else 20, {"ref": "master", "tempo": 1.0, "pitch": 1.0}))
    heard = audio.confirm_one(Target("v", 200, None), [1, 2, 3], tmp_path, 1e12, fetch)
    assert asked == [30, 110] and heard == 80
    assert next(v for k, v in load_scores(tmp_path).items() if k.endswith(":dovada"))["bucata"] == 2


def test_sigur_nu_mai_cere_a_doua_bucata(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(audio, "score_piece", lambda refs, path, sp: Heard(60))
    fetch = lambda i, start, folder, t: asked.append(start) or (folder.mkdir(parents=True, exist_ok=True), (folder / f"{i}.wav").write_bytes(b"x"), folder / f"{i}.wav")[2]
    assert audio.confirm_one(Target("v", 200, None), [1], tmp_path, 1e12, fetch) == 60
    assert asked == [30]


@needs_chromaprint
def test_asculta_tot_cere_scanari_si_se_reia(piese, tmp_path, monkeypatch):
    refs = [("master", Reference(fingerprint(piese / "master.wav", 0, None)))]
    api = FakeApi([video("sped", 32), video("alta"), video("cazut")])
    monkeypatch.setattr(asculta, "call", api)
    fetch = fake_fetch({"sped": piese / "sped.wav", "alta": piese / "alta.wav"})
    out = asculta.listen("trk_x", "", workers=2, every=1, fetch=fetch, folder=tmp_path, refs=refs, out=lambda s: None)
    assert out["sped"] >= 85 and abs(out["sped"].tempo - 1.25) < 0.01 and abs(out["sped"].pitch - 1.25) < 0.01
    assert out["alta"] < 40 and out["cazut"] is None
    assert api.scans == 2
    scores = json.loads((tmp_path / audio.SCORES_FILE).read_text())
    assert all(isinstance(v, float) for k, v in scores.items() if not k.endswith(":dovada"))
    again = asculta.listen("trk_x", "", fetch=fetch, folder=tmp_path, refs=refs, out=lambda s: None)
    assert list(again) == ["cazut"]


@needs_chromaprint
def test_se_leaga_de_referinta_cu_care_seamana(piese, tmp_path, monkeypatch):
    refs = [("master", Reference(fingerprint(piese / "master.wav", 0, None))), ("remix", Reference(fingerprint(piese / "alta.wav", 0, None)))]
    monkeypatch.setattr(asculta, "call", FakeApi([video("alta", None)]))
    out = asculta.listen("trk_x", "", fetch=fake_fetch({"alta": piese / "alta.wav"}), folder=tmp_path, refs=refs, out=lambda s: None)
    assert out["alta"] >= 85 and out["alta"].ref == "remix"


@needs_chromaprint
def test_scanarea_vede_dovada_ascultatorului(piese, tmp_path, monkeypatch):
    refs = [("master", Reference(fingerprint(piese / "master.wav", 0, None)))]
    monkeypatch.setattr(asculta, "call", FakeApi([video("sped", 32)]))
    asculta.listen("trk_x", "", fetch=fake_fetch({"sped": piese / "sped.wav"}), folder=tmp_path, refs=refs, out=lambda s: None)
    heard = audio.confirm([Target("sped", 32, 1.25)], "", fetch=lambda *a: pytest.fail("descărcare"), reference=refs, folder=tmp_path)
    assert heard["sped"] >= 85 and abs(heard["sped"].tempo - 1.25) < 0.01


def test_fara_scanari_doar_asculta(tmp_path, monkeypatch):
    api = FakeApi([video("v")])
    monkeypatch.setattr(asculta, "call", api)
    monkeypatch.setattr(audio, "score_piece", lambda refs, path, sp: Heard.of(70, {"ref": "master"}))
    fetch = lambda i, start, folder, t: (folder.mkdir(parents=True, exist_ok=True), (folder / f"{i}.wav").write_bytes(b"x"), folder / f"{i}.wav")[2]
    out = asculta.listen("trk_x", "", every=0, fetch=fetch, folder=tmp_path, refs=[("master", Reference([1, 2, 3]))], out=lambda s: None)
    assert out["v"] == 70 and api.scans == 0
