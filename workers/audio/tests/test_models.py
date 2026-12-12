import hashlib
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from multivers_audio import AudioError, models

DATA = bytes(range(256)) * 4096  # 1 MiB


class Handler(BaseHTTPRequestHandler):
    ranges: list[str | None] = []
    honor_range = True

    def do_GET(self):  # noqa: N802 (numele cerut de http.server)
        if self.path.startswith("/lipsa"):
            self.send_error(404)
            return
        body = DATA[::-1] if self.path.startswith("/stricat") else DATA
        header = self.headers.get("Range")
        type(self).ranges.append(header)
        start = int(header.split("=")[1].rstrip("-")) if header and type(self).honor_range else 0
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(body) - start))
        self.end_headers()
        self.wfile.write(body[start:])

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    Handler.ranges, Handler.honor_range = [], True
    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def model_file(*urls: str) -> models.ModelFile:
    return models.ModelFile("model.bin", len(DATA), hashlib.sha256(DATA).hexdigest(), urls)


def test_descărcarea_întreagă(server, tmp_path):
    seen = []
    models.fetch(f"{server}/model.bin", tmp_path / "model.bin", len(DATA), lambda done, total: seen.append((done, total)))
    assert (tmp_path / "model.bin").read_bytes() == DATA
    assert seen[-1] == (len(DATA), len(DATA)) and not (tmp_path / "model.bin.part").exists()


def test_descărcarea_întreruptă_continuă_de_unde_a_rămas(server, tmp_path):
    (tmp_path / "model.bin.part").write_bytes(DATA[:300_000])
    models.fetch(f"{server}/model.bin", tmp_path / "model.bin", len(DATA))
    assert Handler.ranges == ["bytes=300000-"]
    assert (tmp_path / "model.bin").read_bytes() == DATA


def test_un_server_care_nu_știe_reluare_nu_strică_fișierul(server, tmp_path):
    Handler.honor_range = False
    (tmp_path / "model.bin.part").write_bytes(DATA[:300_000])
    models.fetch(f"{server}/model.bin", tmp_path / "model.bin", len(DATA))
    assert (tmp_path / "model.bin").read_bytes() == DATA


def test_fișierul_deja_întreg_nu_se_mai_descarcă(server, tmp_path):
    (tmp_path / "model.bin.part").write_bytes(DATA)
    models.fetch(f"{server}/model.bin", tmp_path / "model.bin", len(DATA))
    assert Handler.ranges == [] and (tmp_path / "model.bin").read_bytes() == DATA


def test_dacă_prima_sursă_lipsește_o_ia_de_la_a_doua(server, tmp_path):
    path = models.download(model_file(f"{server}/lipsa.bin", f"{server}/model.bin"), tmp_path)
    assert path.read_bytes() == DATA


def test_fișierul_stricat_nu_rămâne_pe_disc(server, tmp_path):
    with pytest.raises(AudioError, match="nu a putut fi descărcat"):
        models.download(model_file(f"{server}/stricat.bin"), tmp_path, attempts=2)
    assert not (tmp_path / "model.bin").exists()


def test_modelul_e_prezent_doar_la_mărimea_corectă(tmp_path, monkeypatch):
    monkeypatch.setitem(models.FILES, "m", (model_file("http://nicaieri.invalid/model.bin"),))
    assert not models.is_present("m", tmp_path)
    (tmp_path / "model.bin").write_bytes(DATA[:1000])  # descărcare tăiată
    assert not models.is_present("m", tmp_path)
    (tmp_path / "model.bin").write_bytes(DATA)
    assert models.is_present("m", tmp_path)
    models.ensure("m", tmp_path)  # nu atinge rețeaua pentru model


def test_folderul_modelelor_se_poate_muta(tmp_path, monkeypatch):
    monkeypatch.setenv("MULTIVERS_MODELE", str(tmp_path / "altundeva"))
    assert models.model_dir() == tmp_path / "altundeva" and models.model_dir().is_dir()
