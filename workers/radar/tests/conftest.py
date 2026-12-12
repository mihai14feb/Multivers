import pytest


@pytest.fixture(autouse=True)
def fara_descarcari(request, monkeypatch):
    if "descarcari" not in request.keywords:
        monkeypatch.setattr("multivers_radar.worker.confirm", lambda *a, **k: {})
        monkeypatch.setattr("multivers_radar.audio.download", lambda *a, **k: None)
