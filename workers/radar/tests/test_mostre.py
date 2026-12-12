import subprocess

import numpy as np
import pytest

from multivers_radar import audio, mostre

A = "0.3*sin(2*PI*t*220*pow(2,floor(mod(abs(sin(floor(t*3)*12.9898))*43758.5453,12))/12))+0.2*sin(2*PI*t*110*pow(2,floor(mod(abs(sin(floor(t*2)*78.233))*43758.5453,12))/12))"
B = "0.3*sin(2*PI*t*220*pow(2,floor(mod(abs(sin(floor(t*4)*39.346))*43758.5453,12))/12))+0.2*sin(2*PI*t*110*pow(2,floor(mod(abs(sin(floor(t*3)*11.135))*43758.5453,12))/12))"
C = "0.3*sin(2*PI*t*196*pow(2,floor(mod(abs(sin(floor(t*5)*93.989))*43758.5453,12))/12))+0.2*sin(2*PI*t*98*pow(2,floor(mod(abs(sin(floor(t*2.5)*67.345))*43758.5453,12))/12))"


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def song(path, expr, sec):
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{expr}':s=22050:d={sec}", str(path))
    return path


def splice(out, base, insert, at, ins_from, length):
    ffmpeg("-i", str(base), "-i", str(insert), "-filter_complex",
           f"[0:a]atrim=0:{at},asetpts=N/SR/TB[a];[1:a]atrim={ins_from}:{ins_from + length},asetpts=N/SR/TB[b];"
           f"[0:a]atrim={at + length},asetpts=N/SR/TB[c];[a][b][c]concat=n=3:v=0:a=1", str(out))
    return out


def rng_print(n, seed):
    return np.random.default_rng(seed).integers(0, 2**32, n, dtype=np.uint64).astype(np.uint32).tolist()


def test_fragment_copiat_e_gasit_la_locul_lui():
    ref = rng_print(400, 1)
    master = rng_print(600, 2)
    master[200:280] = ref[100:180]
    found = mostre.find(master, [{"id": "mst_x", "title": "X", "artist": "Y", "licensed": False, "fingerprint": ref}])
    assert len(found) == 1
    s = found[0]
    assert s.ref_id == "mst_x" and not s.licensed
    assert abs(s.start_sec - 200 * mostre.FRAME_SEC) < 1.2
    assert abs(s.end_sec - 280 * mostre.FRAME_SEC) < 1.2
    assert abs(s.ref_start_sec - 100 * mostre.FRAME_SEC) < 1.2
    assert s.pct > 90


def test_bitii_schimbati_putin_tot_se_gasesc():
    ref = rng_print(300, 3)
    noisy = np.asarray(ref[50:150], dtype=np.uint32) ^ np.asarray(rng_print(100, 4), dtype=np.uint32) & np.uint32(0x01010101)
    master = rng_print(200, 5) + noisy.tolist() + rng_print(200, 6)
    assert mostre.find(master, [{"id": "r", "title": "R", "artist": "A", "fingerprint": ref}])


def test_fara_fragment_comun_nu_gaseste_nimic():
    lib = [{"id": f"r{i}", "title": "R", "artist": "A", "fingerprint": rng_print(500, 10 + i)} for i in range(3)]
    assert mostre.find(rng_print(800, 99), lib) == []


def test_fragment_prea_scurt_se_ignora():
    ref = rng_print(300, 7)
    master = rng_print(400, 8)
    master[100:120] = ref[0:20]
    assert mostre.find(master, [{"id": "r", "title": "R", "artist": "A", "fingerprint": ref}]) == []


def test_piesa_insasi_se_sare():
    ref = rng_print(300, 9)
    assert mostre.find(ref, [{"id": "mst_trk_a", "title": "A", "artist": "A", "fingerprint": ref}], skip=["mst_trk_a"]) == []


def test_amprente_scurte():
    assert mostre.hits([1, 2, 3], rng_print(100, 1)) == []


@pytest.mark.skipif(not audio.chromaprint_available(), reason="ffmpeg fără Chromaprint")
def test_sample_real_din_audio(tmp_path):
    a, b, c = song(tmp_path / "a.wav", A, 60), song(tmp_path / "b.wav", B, 40), song(tmp_path / "c.wav", C, 40)
    master = splice(tmp_path / "m.wav", a, b, 20, 10, 10)
    lib = tmp_path / "lib"
    mostre.add(b, "Piesa B", "Altcineva", False, lib)
    mostre.add(c, "Piesa C", "Altcineva", True, lib)
    found = mostre.find(mostre.fingerprint(master, 0, None), mostre.load_library(lib))
    assert [s.title for s in found] == ["Piesa B"]
    s = found[0]
    assert 18 <= s.start_sec <= 22 and 28 <= s.end_sec <= 32 and 8 <= s.ref_start_sec <= 12
