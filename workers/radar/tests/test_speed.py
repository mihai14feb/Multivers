"""Viteza exactă a unei variante: înălțimea din spectru, apoi verificarea cu Chromaprint."""

import random
import subprocess

import pytest

from multivers_radar import audio, match, speed
from multivers_radar.audio import Target, confirm

pytestmark = [
    pytest.mark.descarcari,
    pytest.mark.skipif(not audio.chromaprint_available(), reason="ffmpeg fără Chromaprint"),
]

SR = 22050
# Trei voci care schimbă nota la intervale diferite, peste două note ținute (ca o piesă într-o tonalitate):
# destul ca amprenta și spectrul să aibă de ce se prinde.
SONG = (
    "0.25*sin(2*PI*t*220*pow(2,mod(floor(t*2)*7,12)/12))"
    "+0.2*sin(2*PI*t*330*pow(2,mod(floor(t*2)*5,12)/12))"
    "+0.15*sin(2*PI*t*110*pow(2,mod(floor(t*1)*3,12)/12))"
    "+0.2*sin(2*PI*t*196)+0.12*sin(2*PI*t*587.33)+0.08*sin(2*PI*t*1174.66)"
)
OTHER = "0.3*sin(2*PI*t*247*pow(2,mod(floor(t*3)*5,12)/12))+0.2*sin(2*PI*t*123*pow(2,mod(floor(t*1.5)*7,12)/12))"


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def variant(folder, name, pitch, tempo, start=40):
    """Bucata de 30 s a unei variante cu înălțimea × pitch și tempo-ul × tempo."""
    chain = f"asetrate={SR}*{pitch},aresample={SR}"
    if tempo != pitch:
        chain += f",atempo={tempo / pitch:.5f}"
    out = folder / f"{name}.wav"
    ffmpeg("-ss", str(start), "-t", str(32 * tempo + 2), "-i", str(folder / "master.wav"), "-af", chain, "-t", "30", str(out))
    return out


@pytest.fixture(scope="module")
def songs(tmp_path_factory):
    d = tmp_path_factory.mktemp("viteza")
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{SONG}':s={SR}:d=150", str(d / "master.wav"))
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{OTHER}':s={SR}:d=30", str(d / "alta.wav"))
    return d


@pytest.fixture(scope="module")
def reference(songs):
    return speed.reference_file(songs / "master.wav")


@pytest.mark.parametrize("ratio", [1.26, 1.122, 0.83, 0.89, 1.0])
def test_inaltimea_iese_din_spectru(songs, reference, ratio):
    clip = variant(songs, f"p{ratio}", ratio, ratio)
    found, strength = speed.pitch_candidates(reference.spectrum, speed.spectrum(clip))[0]
    assert found == pytest.approx(ratio, rel=0.004)
    assert strength > 0.5


@pytest.mark.parametrize("ratio", [1.26, 1.122, 0.83])
def test_nightcore_si_slowed_intre_treptele_grilei_vechi(songs, reference, ratio):
    """Grila din 5 în 5 % dădea 16-32 % la aceste viteze; acum bucata e recunoscută."""
    clip = variant(songs, f"r{ratio}", ratio, ratio)
    old = match.match_pct(reference.fingerprint, clip, 0, 30, match.RATES)[0]
    new = speed.best_match(reference, clip, speed_hint=ratio * 1.02)
    assert old < 45
    assert new.pct >= 75
    assert new.pitch == pytest.approx(ratio, rel=0.004) and new.tempo == new.pitch


@pytest.mark.parametrize(("pitch", "tempo", "hint"), [(1.12, 1.05, 1.08), (1.08, 0.92, 0.9), (1.0, 1.06, 1.06), (0.84, 0.77, 0.79)])
def test_tempo_schimbat_separat_de_inaltime(songs, reference, pitch, tempo, hint):
    """Cine vrea să scape de Content ID schimbă înălțimea și tempo-ul diferit; durata videoului dă doar o idee de tempo."""
    clip = variant(songs, f"pt{pitch}-{tempo}", pitch, tempo)
    found = speed.best_match(reference, clip, speed_hint=hint)
    assert found.pct >= 60
    assert found.pitch == pytest.approx(pitch, rel=0.006) and found.tempo == pytest.approx(tempo, rel=0.012)


@pytest.mark.parametrize("hint", [None, 1.45])
def test_tempo_gasit_si_fara_durata_sau_cu_una_inselatoare(songs, reference, hint):
    """Un video tăiat sau lungit are o durată care nu spune nimic despre tempo: căutarea largă îl găsește oricum."""
    clip = variant(songs, "fara-durata", 1.1, 0.8)
    found = speed.best_match(reference, clip, speed_hint=hint)
    assert found.pct >= 55 and found.tempo == pytest.approx(0.8, rel=0.015)


def test_alta_piesa_ramane_jos(songs, reference):
    assert speed.best_match(reference, songs / "alta.wav", speed_hint=1.0).pct < 25


def test_bucata_muta_sau_prea_scurta_nu_strica_nimic(songs, reference):
    ffmpeg("-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", "0.4", str(songs / "scurt.wav"))
    assert speed.spectrum(songs / "scurt.wav") is None
    assert speed.best_match(reference, songs / "scurt.wav", speed_hint=1.1).pct < 25


def test_radarul_confirma_un_nightcore_la_viteza_nestandard(songs, reference, tmp_path):
    clips = {"nc": variant(songs, "nc", 1.122, 1.122), "alta": songs / "alta.wav"}

    def fetch(youtube_id, start, folder, timeout):
        folder.mkdir(parents=True, exist_ok=True)
        out = folder / f"{youtube_id}.wav"
        out.write_bytes(clips[youtube_id].read_bytes())
        return out

    targets = [Target("nc", 134, 150 / 134), Target("alta", 150, 1.0)]
    heard = confirm(targets, "", fetch=fetch, reference=reference, folder=tmp_path)
    assert audio.confirmed_by_audio(heard["nc"]) and heard["nc"] >= 75
    assert not audio.confirmed_by_audio(heard["alta"])
    # scorurile s-au salvat pe loc, cu eticheta masterului
    tags = {f"{i}:{audio.score_tag(reference)}" for i in ("nc", "alta")}
    assert set(audio.load_scores(tmp_path)) == tags | {f"{t}:dovada" for t in tags}
    assert abs(heard["nc"].tempo - 1.122) < 0.01 and abs(heard["nc"].pitch - 1.122) < 0.01


def test_amprentele_in_grup_sunt_cele_luate_pe_rand(songs):
    clip = variant(songs, "grup", 1.15, 1.15)
    pairs = [(1.15, 1.15), (1.1, 1.1), (1.15, 1.05)]
    together = match.fingerprints(clip, 0, 30, pairs)
    assert len(together) == 3 and all(len(f) > 100 for f in together)
    alone = match.fingerprint(clip, 0, 30, 1.15)
    assert match.bit_similarity(together[0], alone) > 0.97
    assert match.bit_similarity(together[1], alone) < 0.9


def test_asezarea_rapida_da_aceleasi_rezultate_ca_buclele():
    def slow(reference, fragment, min_overlap=match.MIN_OVERLAP):
        need = min(max(min_overlap, len(fragment) // 2), len(reference), len(fragment))
        best, best_offset = 0.0, 0
        for offset in range(-(len(fragment) - need), len(reference) - need + 1):
            ref, frag = reference[max(0, offset) :], fragment[max(0, -offset) :]
            if min(len(ref), len(frag)) < need:
                continue
            score = match.bit_similarity(ref, frag)
            if score > best:
                best, best_offset = score, offset
        return best, best_offset

    rng = random.Random(7)
    for ref_len, frag_len, at in [(300, 60, 100), (300, 60, 270), (300, 60, -25), (40, 90, 0), (64, 64, 0), (50, 30, 20)]:
        ref = [rng.getrandbits(32) for _ in range(ref_len)]
        frag = [rng.getrandbits(32) for _ in range(frag_len)]
        for i in range(frag_len):  # fragmentul e o bucată din referință, cu câțiva biți stricați
            if 0 <= at + i < ref_len:
                frag[i] = ref[at + i] ^ (1 << rng.randrange(32) if rng.random() < 0.3 else 0)
        fast, expected = match.best_alignment(ref, frag), slow(ref, frag)
        assert fast[1] == expected[1] and fast[0] == pytest.approx(expected[0])
    assert match.best_alignment([], [1, 2]) == (0.0, 0)
