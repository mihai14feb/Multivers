from pathlib import Path
import shutil
import subprocess
import time

import pytest

from multivers_radar import audio
from multivers_radar.match import fingerprint
from multivers_radar.audio import Target, cached_clip, clip_start, combine, confirm, rates_near

pytestmark = pytest.mark.descarcari
needs_chromaprint = pytest.mark.skipif(not audio.chromaprint_available(), reason="ffmpeg fără Chromaprint")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


@pytest.fixture(scope="module")
def piese(tmp_path_factory):
    if not audio.chromaprint_available():
        pytest.skip("ffmpeg fără Chromaprint")
    d = tmp_path_factory.mktemp("piese")
    expr = "0.3*sin(2*PI*t*220*pow(2,mod(floor(t*3)*7,12)/12))+0.2*sin(2*PI*t*110*pow(2,mod(floor(t*2)*5,12)/12))"
    other = "0.3*sin(2*PI*t*220*pow(2,mod(floor(t*4)*5,12)/12))+0.2*sin(2*PI*t*110*pow(2,mod(floor(t*3)*7,12)/12))"
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{expr}':s=22050:d=90", str(d / "master.wav"))
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{other}':s=22050:d=40", str(d / "alta.wav"))
    ffmpeg(
        "-ss",
        "30",
        "-t",
        "40",
        "-i",
        str(d / "master.wav"),
        "-af",
        "asetrate=22050*1.25,aresample=22050",
        str(d / "sped.wav"),
    )
    return d


def fake_fetch(sources, delay=0.0):
    def fetch(youtube_id, start, folder, timeout):
        time.sleep(delay)
        if youtube_id not in sources:
            return None
        folder.mkdir(parents=True, exist_ok=True)
        out = folder / f"{youtube_id}.wav"
        ffmpeg("-ss", str(start), "-t", str(audio.CLIP_SEC), "-i", str(sources[youtube_id]), str(out))
        return out

    return fetch


def test_rates_near_incepe_cu_viteza_estimata():
    assert rates_near(1.25)[0] == 1.25
    assert len(rates_near(0.8)) == 4 and 0.8 in rates_near(0.8)
    assert rates_near(None) == list(audio.RATES)


def test_clip_start_sare_intro_doar_la_videouri_lungi():
    assert clip_start(180) == 30
    assert clip_start(40) == 0
    assert clip_start(None) == 0


def test_combine():
    assert combine(60.0, None) == 60.0
    assert combine(60.0, 100.0) == 88.0
    assert combine(90.0, 0.0) == 27.0


def test_cached_clip_ignora_fisierele_goale(tmp_path):
    (tmp_path / "abc.m4a").write_bytes(b"")
    assert cached_clip(tmp_path, "abc") is None
    (tmp_path / "abc.webm").write_bytes(b"x")
    assert cached_clip(tmp_path, "abc") == tmp_path / "abc.webm"


def test_fara_chromaprint_ramane_pe_metadate(monkeypatch):
    monkeypatch.setattr(audio, "chromaprint_available", lambda: False)
    assert confirm([Target("v", 120, 1.0)], "tracks/x/master.wav", fetch=lambda *a: pytest.fail("descărcare")) == {}


def test_fara_yt_dlp_ramane_pe_metadate(monkeypatch):
    monkeypatch.setattr(audio, "chromaprint_available", lambda: True)
    monkeypatch.setattr(audio, "ytdlp_cmd", lambda: None)
    assert audio.download("v", 0, audio.Path("."), 30) is None


def test_masterul_lipsa_nu_opreste_radarul(monkeypatch, tmp_path):
    monkeypatch.setattr(audio, "chromaprint_available", lambda: True)
    monkeypatch.setenv("MULTIVERS_STORAGE", "local")
    monkeypatch.setenv("MULTIVERS_STORAGE_DIR", str(tmp_path / "gol"))
    assert confirm([Target("v", 120, 1.0)], "tracks/nu/exista.wav", fetch=lambda *a: None, folder=tmp_path) == {}


def test_comanda_yt_dlp_descarca_doar_30_de_secunde(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"], seen["timeout"] = cmd, kw["timeout"]
        (tmp_path / "abc.m4a").write_bytes(b"audio")

    monkeypatch.setattr(audio, "ytdlp_cmd", lambda: ["yt-dlp"])
    monkeypatch.setattr(audio.subprocess, "run", fake_run)
    assert audio.download("abc", 30, tmp_path, 20) == tmp_path / "abc.m4a"
    assert seen["cmd"][seen["cmd"].index("--download-sections") + 1] == "*30-60"
    assert seen["cmd"][-1] == "https://www.youtube.com/watch?v=abc"
    assert seen["timeout"] == 20


def test_descarcarea_cazuta_nu_opreste_radarul(monkeypatch, tmp_path):
    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)

    monkeypatch.setattr(audio, "ytdlp_cmd", lambda: ["yt-dlp"])
    monkeypatch.setattr(audio.subprocess, "run", boom)
    assert audio.download("abc", 0, tmp_path, 5) is None


@needs_chromaprint
def test_confirma_variantele_dupa_sunet(piese, tmp_path):
    reference = fingerprint(piese / "master.wav", 0, None)
    targets = [Target("sped", 32, 1.25), Target("alta", 40, 1.0), Target("cazut", 120, 1.0)]
    fetch = fake_fetch({"sped": piese / "sped.wav", "alta": piese / "alta.wav"})
    heard = confirm(targets, "", fetch=fetch, reference=reference, folder=tmp_path)
    assert heard["sped"] >= 85
    assert heard["alta"] < 25
    assert "cazut" not in heard


@needs_chromaprint
def test_limita_de_timp_opreste_scanarea(piese, tmp_path):
    reference = fingerprint(piese / "master.wav", 0, None)
    targets = [Target(f"v{i}", 72, 1.25) for i in range(3)]
    fetch = fake_fetch({f"v{i}": piese / "sped.wav" for i in range(3)}, delay=3)
    start = time.monotonic()
    assert confirm(targets, "", budget_sec=1, fetch=fetch, reference=reference, folder=tmp_path) == {}
    assert time.monotonic() - start < 2


@needs_chromaprint
def test_doar_primele_zece_videouri(piese, tmp_path):
    reference = fingerprint(piese / "master.wav", 0, None)
    asked = []

    def fetch(youtube_id, start, folder, timeout):
        asked.append(youtube_id)

    confirm([Target(f"v{i}", 72, 1.25) for i in range(15)], "", fetch=fetch, reference=reference, folder=tmp_path)
    assert len(asked) == audio.MAX_VIDEOS


def test_pragul_dupa_sunet():
    from multivers_radar.audio import AUDIO_MIN_PCT, AUDIO_OTHER_PCT, confirmed_by_audio, other_recording

    assert (AUDIO_MIN_PCT, AUDIO_OTHER_PCT) == (40.0, 10.0)
    assert confirmed_by_audio(40.0) and not confirmed_by_audio(39.9)
    assert other_recording(9.9) and not other_recording(10.0)
    assert not confirmed_by_audio(None) and not other_recording(None)  # neascultat: decid metadatele


def test_scorul_final():
    from multivers_radar.audio import final_pct

    assert final_pct(72.0, None) == 72.0  # neascultat
    assert final_pct(60.0, 40.0) == 90.0 and final_pct(60.0, 88.0) == 98.0 and final_pct(60.0, 100.0) == 100.0
    assert final_pct(97.0, 45.0) == 97.0  # confirmarea nu scade o estimare mai bună
    assert final_pct(100.0, 20.0) == 44.0  # ascultat, neconfirmat: 70 % sunet + 30 % metadate


def test_yt_dlp_primeste_node_cand_nu_are_deno(monkeypatch):
    """Fără motor JavaScript, YouTube răspunde 403 (văzut pe laptopul de demo, care are Node, nu Deno)."""
    from multivers_radar import audio as a

    tools = {"node": "/usr/bin/node"}
    monkeypatch.setattr(a.shutil, "which", lambda name: tools.get(name))
    monkeypatch.setattr(a.importlib.util, "find_spec", lambda name: None if name == "yt_dlp_ejs" else object())
    assert a.js_args() == ["--js-runtimes", "node", "--remote-components", "ejs:github"]
    assert a.ytdlp_cmd()[-4:] == ["--js-runtimes", "node", "--remote-components", "ejs:github"]

    monkeypatch.setattr(a.importlib.util, "find_spec", lambda name: object())
    assert a.js_args() == ["--js-runtimes", "node"]
    tools["deno"] = "/usr/bin/deno"
    assert a.js_args() == []
    tools.clear()
    assert a.js_args() == []


@needs_chromaprint
def test_fiecare_scanare_aude_tot_ce_e_descarcat_si_inca_zece(piese, tmp_path):
    reference = fingerprint(piese / "master.wav", 0, None)
    targets = [Target(f"v{i:02}", 72, 1.25) for i in range(25)]
    for t in targets[15:18]:  # trei descărcate la o scanare de dinainte, mai jos în listă
        shutil.copy(piese / "sped.wav", tmp_path / f"{t.youtube_id}.wav")
    asked = []

    def fetch(youtube_id, start, folder, timeout):
        asked.append(youtube_id)

    heard = confirm(targets, "", fetch=fetch, reference=reference, folder=tmp_path)
    assert set(heard) == {"v15", "v16", "v17"} and min(heard.values()) >= 85
    assert sorted(asked) == [f"v{i:02}" for i in range(10)]  # descărcările merg în paralel: ordinea nu contează


def test_bucata_rupta_se_sterge_ca_sa_fie_luata_din_nou(tmp_path):
    broken = tmp_path / "rupt.webm"
    broken.write_bytes(b"nu e sunet")
    out = audio.confirm_one(Target("rupt", 72, 1.0), [1, 2, 3], tmp_path, time.monotonic() + 30, lambda *a: None)
    assert out is None and not broken.exists()


@needs_chromaprint
def test_scorul_calculat_o_data_nu_se_mai_calculeaza(piese, tmp_path, monkeypatch):
    reference = fingerprint(piese / "master.wav", 0, None)
    fetch = fake_fetch({"sped": piese / "sped.wav"})
    first = confirm([Target("sped", 32, 1.25)], "", fetch=fetch, reference=reference, folder=tmp_path)
    assert first["sped"] >= 85 and (tmp_path / audio.SCORES_FILE).exists()

    def boom(*a, **k):
        raise AssertionError("nu trebuia calculat din nou")

    monkeypatch.setattr(audio, "match_pct", boom)
    again = confirm([Target("sped", 32, 1.25)], "", fetch=boom, reference=reference, folder=tmp_path)
    assert again == first
    other = confirm([Target("sped", 32, 1.25)], "", fetch=boom, reference=reference[:-50], folder=tmp_path, budget_sec=1)
    assert other == {}  # alt master: scorul vechi nu se folosește


@needs_chromaprint
def test_descarcarea_inceputa_se_termina_dupa_limita_si_scorul_ramane(piese, tmp_path):
    """YouTube dă bucata cam la viteza de redare: oprită la limită, ar fi luată de la zero la fiecare scanare."""
    reference = fingerprint(piese / "master.wav", 0, None)
    asked = []

    def fetch(youtube_id, start, folder, timeout):
        asked.append((youtube_id, timeout))
        return fake_fetch({"sped": piese / "sped.wav"}, delay=1.5)(youtube_id, start, folder, timeout)

    targets = [Target("sped", 32, 1.25)]
    start = time.monotonic()
    assert confirm(targets, "", budget_sec=0.5, grace_sec=20, fetch=fetch, reference=reference, folder=tmp_path) == {}
    assert time.monotonic() - start < 1.2
    assert asked[0][1] > 15  # descărcarea a primit și răgazul
    # o scanare pornită între timp nu o descarcă a doua oară
    assert confirm(targets, "", budget_sec=0.2, grace_sec=20, fetch=fetch, reference=reference, folder=tmp_path) == {}
    assert len(asked) == 1
    for _ in range(100):
        if audio.load_scores(tmp_path):
            break
        time.sleep(0.1)
    heard = confirm(targets, "", budget_sec=5, fetch=fetch, reference=reference, folder=tmp_path)
    assert heard["sped"] >= 85 and len(asked) == 1



def test_scorul_nu_sterge_fisierul_cand_nu_se_poate_citi(tmp_path, monkeypatch):
    from multivers_radar import audio as a

    a.save_scores(tmp_path, {"vechi:v2:x": 80.0})
    real = Path.read_text

    def busy(self, *args, **kwargs):
        if self.name == a.SCORES_FILE:
            raise PermissionError("folosit de alt proces")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", busy)
    monkeypatch.setattr(a.time, "sleep", lambda s: None)
    a.remember_score(tmp_path, "nou:v2:x", 50.0)
    monkeypatch.setattr(Path, "read_text", real)
    assert a.load_scores(tmp_path) == {"vechi:v2:x": 80.0}  # n-a pornit de la gol


def test_doua_procese_nu_pierd_scoruri(tmp_path):
    import multiprocessing as mp

    procs = [mp.get_context("spawn").Process(target=_scrie_scoruri, args=(str(tmp_path), n)) for n in range(4)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(60)
    from multivers_radar import audio as a

    scores = a.load_scores(tmp_path)
    assert len(scores) == 4 * 25
    assert not (tmp_path / f"{a.SCORES_FILE}.lock").exists()


def _scrie_scoruri(folder: str, n: int) -> None:
    from multivers_radar import audio as a

    for i in range(25):
        a.remember_score(Path(folder), f"v{n}_{i}:v2:x", float(i))
