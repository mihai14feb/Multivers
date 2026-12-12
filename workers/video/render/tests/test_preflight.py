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


def test_hook_ul_in_romana_are_prioritate():
    from multivers_contracts.models import Hook

    en, ro = Hook(lang="en", text="english"), Hook(lang="ro", text="română")
    assert worker.pick_hook([en, ro]).text == "română"
    assert worker.pick_hook([en]).text == "english"
