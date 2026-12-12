import shutil
import subprocess
from pathlib import Path

import pytest

from multivers_radar import match

from multivers_radar.audio import chromaprint_available

needs_ffmpeg = pytest.mark.skipif(not chromaprint_available(), reason="ffmpeg lipsește sau nu are Chromaprint")


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def melody(path, a: int, b: int, c: int, d: int, seconds: int = 90) -> None:
    expr = (
        f"0.3*sin(2*PI*t*220*pow(2,mod(floor(t*{a})*{b},12)/12))+0.2*sin(2*PI*t*110*pow(2,mod(floor(t*{c})*{d},12)/12))"
    )
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{expr}':s=22050:d={seconds}", str(path))


@pytest.fixture(scope="module")
def songs(tmp_path_factory):
    d = tmp_path_factory.mktemp("audio")
    melody(d / "piesa.wav", 3, 7, 2, 5)
    melody(d / "alta.wav", 4, 5, 3, 7)
    ffmpeg("-i", str(d / "piesa.wav"), "-af", "asetrate=22050*1.25,aresample=22050", str(d / "sped_up.wav"))
    ffmpeg(
        "-i",
        str(d / "piesa.wav"),
        "-af",
        "asetrate=22050*0.8,aresample=22050,aecho=0.8:0.7:60:0.4",
        str(d / "slowed.wav"),
    )
    ffmpeg("-ss", "20", "-t", "30", "-i", str(d / "piesa.wav"), "-af", "volume=0.6", str(d / "fragment.wav"))
    ffmpeg("-i", str(d / "piesa.wav"), "-af", "volume=0.5", "-c:a", "libmp3lame", str(d / "reurcat.mp3"))
    return d


def test_bit_similarity():
    assert match.bit_similarity([0xFFFFFFFF, 0], [0xFFFFFFFF, 0]) == 1.0
    assert match.bit_similarity([0xFFFFFFFF], [0]) == 0.0
    assert match.bit_similarity([0x0000FFFF], [0]) == 0.5
    assert match.bit_similarity([], [1]) == 0.0


def test_to_pct_limitat_intre_0_si_100():
    assert match.to_pct(1.0) == 100.0
    assert match.to_pct(match.RANDOM_SIMILARITY) == 0.0
    assert match.to_pct(0.2) == 0.0


def test_best_alignment_gaseste_decalajul():
    reference = [(i * 2654435761) & 0xFFFFFFFF for i in range(200)]
    fragment = reference[70:120]
    score, offset = match.best_alignment(reference, fragment)
    assert score == 1.0
    assert offset == 70


def test_decode_raw_ignora_octetii_in_plus():
    assert match.decode_raw((1).to_bytes(4, "little") + (7).to_bytes(4, "little") + b"\x01") == [1, 7]


def test_audio_filter_inverseaza_viteza():
    assert match.audio_filter(1.0) == "aresample=11025"
    assert "asetrate=8820.000" in match.audio_filter(1.25)


def test_dedupe_pastreaza_varianta_cu_cele_mai_multe_vizualizari():
    a = [(i * 2654435761) & 0xFFFFFFFF for i in range(100)]
    b = [(i * 40503 + 17) & 0xFFFFFFFF ^ 0xA5A5A5A5 for i in range(100)]
    fps = {"v1": a, "v2": list(a), "v3": b}
    assert sorted(map(sorted, match.duplicate_groups(fps))) == [["v1", "v2"], ["v3"]]
    assert match.dedupe(fps, {"v1": 10, "v2": 500, "v3": None}) == {"v2": ["v1"], "v3": []}


def test_fara_ffmpeg_eroare_clara(monkeypatch):
    monkeypatch.setattr(match.shutil, "which", lambda _: None)
    with pytest.raises(match.FingerprintError, match="ffmpeg"):
        match.fingerprint("orice.wav")


@needs_ffmpeg
def test_fisier_stricat_eroare_clara(tmp_path):
    bad = tmp_path / "stricat.wav"
    bad.write_bytes(b"nu e audio")
    with pytest.raises(match.FingerprintError, match="stricat.wav"):
        match.fingerprint(bad)


@needs_ffmpeg
def test_fragmentul_din_piesa_se_potriveste(songs):
    reference = match.fingerprint(songs / "piesa.wav")
    pct, rate = match.match_pct(reference, songs / "fragment.wav", start_sec=0)
    assert pct >= 80
    assert rate == 1.0


@needs_ffmpeg
def test_sped_up_se_recunoaste_dupa_ce_inversam_viteza(songs):
    reference = match.fingerprint(songs / "piesa.wav")
    pct, rate = match.match_pct(reference, songs / "sped_up.wav", start_sec=10)
    assert pct >= 90
    assert rate == 1.25
    assert match.match_pct(reference, songs / "sped_up.wav", start_sec=10, rates=[1.0])[0] < 30


@needs_ffmpeg
def test_slowed_reverb_trece_de_jumatate(songs):
    reference = match.fingerprint(songs / "piesa.wav")
    pct, rate = match.match_pct(reference, songs / "slowed.wav", start_sec=10)
    assert pct >= 50
    assert rate == 0.8


@needs_ffmpeg
def test_alta_piesa_nu_se_potriveste(songs):
    reference = match.fingerprint(songs / "piesa.wav")
    pct, _ = match.match_pct(reference, songs / "alta.wav", start_sec=10)
    assert pct < 25


@needs_ffmpeg
def test_reurcarea_e_duplicat(songs):
    fps = {
        "original": match.fingerprint(songs / "piesa.wav", 10, 30),
        "reurcat": match.fingerprint(songs / "reurcat.mp3", 10, 30),
        "alta": match.fingerprint(songs / "alta.wav", 10, 30),
    }
    assert match.dedupe(fps, {"original": 900, "reurcat": 40}) == {"original": ["reurcat"], "alta": []}


@needs_ffmpeg
def test_amprenta_masterului_din_stocarea_pe_disc(songs, tmp_path):
    from multivers_contracts.storage import make_client, put_bytes

    store = make_client(backend="local", directory=str(tmp_path / "obiecte"))
    put_bytes(store, "multivers", "tracks/trk_noapte/master.wav", (songs / "piesa.wav").read_bytes(), "audio/wav")
    from_store = match.fingerprint_key("tracks/trk_noapte/master.wav", store=store, bucket="multivers")
    assert from_store == match.fingerprint(songs / "piesa.wav")


def test_amprenta_din_stocare_citeste_un_fisier_inchis(tmp_path, monkeypatch):
    """Pe Windows, ffmpeg nu poate deschide un fișier temporar ținut deschis de Python."""
    from multivers_contracts.storage import make_client, put_bytes

    store = make_client(backend="local", directory=str(tmp_path / "obiecte"))
    put_bytes(store, "multivers", "tracks/trk_x/master.flac", b"sunet", "audio/flac")
    seen = []

    def fake(path, start_sec=0, length_sec=120, rate=1.0):
        seen.append(Path(path))
        with open(path, "rb") as f:  # un al doilea cititor, ca ffmpeg
            assert f.read() == b"sunet"
        return [1, 2, 3]

    monkeypatch.setattr(match, "fingerprint", fake)
    assert match.fingerprint_key("tracks/trk_x/master.flac", store=store, bucket="multivers") == [1, 2, 3]
    assert seen[0].suffix == ".flac" and not seen[0].exists()

