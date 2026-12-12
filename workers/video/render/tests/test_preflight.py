from pathlib import Path

import pytest
from multivers_contracts.storage import LocalClient

from multivers_render import preflight, remotion, worker


def test_un_rand_pentru_fiecare_verificare_si_numara_problemele():
    def bad():
        raise preflight.Problem("instalează X")

    def warn():
        raise preflight.Warn("merge și așa")

    def broken():
        raise ValueError("stricat")

    lines = []
    problems = preflight.run([("A", lambda: "bine"), ("B", bad), ("C", warn), ("D", broken)], out=lines.append)
    assert problems == 2
    assert "OK" in lines[0] and "LIPSEȘTE B: instalează X" in lines[1] and "ATENȚIE" in lines[2] and "EROARE" in lines[3]


def test_node_lipsa_spune_ce_sa_instalezi(monkeypatch):
    monkeypatch.setattr(preflight.shutil, "which", lambda _tool: None)
    with pytest.raises(preflight.Problem, match="Instalează Node 22"):
        preflight.check_node()


def test_fisiere_criptate_fara_pqcrypto_sunt_semnalate(tmp_path, monkeypatch):
    client = LocalClient(tmp_path)
    (tmp_path / "multivers" / "tracks").mkdir(parents=True)
    (tmp_path / "multivers" / "tracks" / "v.wav").write_bytes(b"MVPQ\x01restul")
    monkeypatch.setattr(preflight.storage, "make_client", lambda: client)
    monkeypatch.setattr(preflight.storage, "encryption_enabled", lambda: False)
    with pytest.raises(preflight.Problem, match="packages/pqcrypto"):
        preflight.check_storage()


def test_stocarea_goala_e_in_regula(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight.storage, "make_client", lambda: LocalClient(tmp_path / "obiecte"))
    monkeypatch.setattr(preflight.storage, "encryption_enabled", lambda: False)
    assert "necriptate" in preflight.check_storage()


def test_randarea_blocata_e_oprita(monkeypatch, tmp_path):
    """Un proces care nu se termină e oprit după limita de timp."""
    script = tmp_path / "sta.mjs"
    script.write_text("setInterval(() => {}, 1000);", encoding="utf-8")
    monkeypatch.setattr(remotion, "SCRIPT", script)
    monkeypatch.setattr(remotion, "remotion_dir", lambda: tmp_path)
    monkeypatch.setenv("MULTIVERS_RENDER_TIMEOUT", "1")
    with pytest.raises(RuntimeError, match="a fost oprită"):
        remotion.render("HookMare", {}, tmp_path, tmp_path / "out.mp4")


def _repo(tmp_path, monkeypatch):
    project = tmp_path / "workers" / "video" / "remotion"
    (project / "node_modules").mkdir(parents=True)
    monkeypatch.setattr(remotion, "remotion_dir", lambda: project)
    monkeypatch.setattr(remotion, "repo_root", lambda _start=None: tmp_path)
    monkeypatch.delenv("REMOTION_BROWSER_EXECUTABLE", raising=False)
    return project


def test_node_porneste_din_proiectul_remotion(tmp_path, monkeypatch):
    project = _repo(tmp_path, monkeypatch)
    assert remotion.node_cwd() == project  # fără niciun browser: se descarcă în proiect
    (project / "node_modules" / ".remotion").mkdir()
    (tmp_path / ".remotion").mkdir()
    assert remotion.node_cwd() == project  # browserul din proiect are prioritate


def test_browserul_vechi_din_radacina_e_folosit_in_continuare(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch)
    (tmp_path / ".remotion").mkdir()
    assert remotion.node_cwd() == tmp_path


def test_node_chiar_ruleaza_din_folderul_ales(tmp_path, monkeypatch):
    project = _repo(tmp_path, monkeypatch)
    script = tmp_path / "unde.mjs"
    script.write_text("console.log(JSON.stringify({ cwd: process.cwd() }));", encoding="utf-8")
    monkeypatch.setattr(remotion, "SCRIPT", script)
    events, code, timed_out, _ = remotion._run_node([])
    assert code == 0 and not timed_out
    assert Path(events[0]["cwd"]).resolve() == project.resolve()


def test_verificarea_gaseste_browserul_copiat_cu_node_modules(tmp_path, monkeypatch):
    project = _repo(tmp_path, monkeypatch)
    with pytest.raises(preflight.Warn, match="nu e descărcat"):
        preflight.check_browser()
    shell = project / "node_modules" / ".remotion" / "chrome-headless-shell" / "win64" / "chrome-headless-shell-win64"
    shell.mkdir(parents=True)
    (shell / "chrome-headless-shell.exe").write_bytes(b"MZ")
    assert str(project / "node_modules" / ".remotion") in preflight.check_browser()


def test_rezerva_fara_cheie_e_atentionare(monkeypatch, tmp_path):
    from multivers_clips import Stock

    monkeypatch.setattr(worker, "make_stock", lambda: Stock(tmp_path, key=""))
    with pytest.raises(preflight.Warn, match="PIXABAY_API_KEY"):
        preflight.check_stock()


def test_hook_ul_in_romana_are_prioritate():
    from multivers_contracts.models import Hook

    en, ro = Hook(lang="en", text="english"), Hook(lang="ro", text="română")
    assert worker.pick_hook([en, ro]).text == "română"
    assert worker.pick_hook([en]).text == "english"
