from __future__ import annotations

import shutil
import subprocess
import tempfile
from array import array
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import numpy as np

SAMPLE_RATE = 11025
RATES: tuple[float, ...] = (1.0, 0.75, 0.8, 0.85, 0.9, 0.95, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3, 1.35)
MIN_OVERLAP = 20
RANDOM_SIMILARITY = 0.65
DUPLICATE_PCT = 85.0

Fingerprint = Sequence[int]


class FingerprintError(Exception):
    pass


def ffmpeg_path() -> str:
    path = shutil.which("ffmpeg")
    if path is None:
        raise FingerprintError("Lipsește ffmpeg. Instalează-l (apt install ffmpeg) ca să calculez amprentele.")
    return path


def audio_filter(rate: float) -> str:
    if rate == 1.0:
        return f"aresample={SAMPLE_RATE}"
    return f"aresample={SAMPLE_RATE},asetrate={SAMPLE_RATE / rate:.3f},aresample={SAMPLE_RATE}"


def fingerprint(path: Path | str, start_sec: float = 0, length_sec: float | None = 120, rate: float = 1.0) -> list[int]:
    cmd = [ffmpeg_path(), "-v", "error", "-nostdin"]
    if start_sec:
        cmd += ["-ss", str(start_sec)]
    if length_sec:
        cmd += ["-t", str(length_sec)]
    cmd += ["-i", str(path), "-vn", "-ac", "1", "-af", audio_filter(rate)]
    cmd += ["-f", "chromaprint", "-fp_format", "raw", "-"]
    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0:
        raise FingerprintError(
            f"Nu pot calcula amprenta pentru {Path(path).name}: {proc.stderr.decode(errors='replace').strip()}"
        )
    return decode_raw(proc.stdout)


def pair_filter(pitch: float, tempo: float) -> str:
    """Readuce la forma masterului o bucată cu înălțimea × `pitch` și tempo-ul × `tempo`.

    Reeșantionarea cu 1/pitch repară înălțimea și lasă tempo-ul la tempo/pitch; `atempo` repară restul.
    """
    out = f"asetrate={SAMPLE_RATE / pitch:.3f},aresample={SAMPLE_RATE}"
    return out if pitch == tempo else f"{out},atempo={pitch / tempo:.5f}"


def fingerprints(
    path: Path | str, start_sec: float, length_sec: float | None, pairs: Sequence[tuple[float, float]], batch: int = 24
) -> list[list[int]]:
    """Câte o amprentă pentru fiecare pereche (înălțime, tempo), cu o singură pornire de ffmpeg la `batch` perechi.

    Pe Windows, pornirea lui ffmpeg costă mai mult decât amprenta, deci 20 de rulări separate ar dura de 5-6 ori mai mult.
    """
    out: list[list[int]] = []
    for first in range(0, len(pairs), batch):
        chunk = pairs[first : first + batch]
        with tempfile.TemporaryDirectory(prefix="mv-amprente-") as tmp:
            cmd = [ffmpeg_path(), "-v", "error", "-nostdin", "-y"]
            if start_sec:
                cmd += ["-ss", str(start_sec)]
            if length_sec:
                cmd += ["-t", str(length_sec)]
            cmd += ["-i", str(path), "-vn"]
            split = "".join(f"[s{i}]" for i in range(len(chunk)))
            graph = f"[0:a]aformat=channel_layouts=mono,aresample={SAMPLE_RATE},asplit={len(chunk)}{split};"
            graph += ";".join(f"[s{i}]{pair_filter(p, t)}[o{i}]" for i, (p, t) in enumerate(chunk))
            cmd += ["-filter_complex", graph]
            files = [Path(tmp) / f"{i}.fp" for i in range(len(chunk))]
            for i, file in enumerate(files):
                cmd += ["-map", f"[o{i}]", "-f", "chromaprint", "-fp_format", "raw", str(file)]
            proc = subprocess.run(cmd, capture_output=True, check=False)
            if proc.returncode != 0:
                raise FingerprintError(
                    f"Nu pot calcula amprentele pentru {Path(path).name}: {proc.stderr.decode(errors='replace').strip()[-400:]}"
                )
            out += [decode_raw(file.read_bytes()) for file in files]
    return out


def fingerprint_key(
    key: str, start_sec: float = 0, length_sec: float | None = 120, store=None, bucket=None
) -> list[int]:
    from multivers_contracts.storage import bucket_name, get_bytes, make_client

    data = get_bytes(store or make_client(), bucket or bucket_name(), key)
    # Fișier închis într-un folder temporar: pe Windows, ffmpeg nu poate deschide un NamedTemporaryFile încă deschis.
    with tempfile.TemporaryDirectory(prefix="mv-amprenta-") as tmp:
        path = Path(tmp) / f"master{Path(key).suffix}"
        path.write_bytes(data)
        return fingerprint(path, start_sec, length_sec)


def decode_raw(raw: bytes) -> list[int]:
    usable = len(raw) - len(raw) % 4
    values = array("I")
    values.frombytes(raw[:usable])
    if values.itemsize != 4:
        raise FingerprintError("Platformă nesuportată pentru amprente.")
    return list(values)


def bit_similarity(a: Fingerprint, b: Fingerprint) -> float:
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    errors = sum(((x ^ y) & 0xFFFFFFFF).bit_count() for x, y in zip(a, b))
    return 1 - errors / (32 * n)


def to_pct(similarity: float) -> float:
    return round(max(0.0, min(1.0, (similarity - RANDOM_SIMILARITY) / (1 - RANDOM_SIMILARITY))) * 100, 1)


def best_alignment(reference: Fingerprint, fragment: Fingerprint, min_overlap: int = MIN_OVERLAP) -> tuple[float, int]:
    """Cea mai bună așezare a fragmentului peste referință: (asemănarea biților, decalajul în cadre).

    Cu numpy, fiindcă se cheamă pentru zeci de viteze pe bucată; aceeași ordine și aceleași rezultate ca varianta
    cu bucle: decalajele negative, apoi cele cu fragmentul întreg în referință, apoi cele de la capăt.
    """
    if not len(reference) or not len(fragment):
        return 0.0, 0
    ref = np.asarray(reference, dtype=np.uint32)
    frag = np.asarray(fragment, dtype=np.uint32)
    need = min(max(min_overlap, len(frag) // 2), len(ref), len(frag))
    best, best_offset = 0.0, 0

    def partial(offset: int) -> None:
        nonlocal best, best_offset
        r, f = ref[max(0, offset) :], frag[max(0, -offset) :]
        n = min(len(r), len(f))
        if n < need:
            return
        score = 1 - int(np.bitwise_count(r[:n] ^ f[:n]).sum()) / (32 * n)
        if score > best:
            best, best_offset = score, offset

    for offset in range(-(len(frag) - need), 0):
        partial(offset)
    full = len(ref) - len(frag)
    if full >= 0:
        errors = np.bitwise_count(np.lib.stride_tricks.sliding_window_view(ref, len(frag)) ^ frag).sum(axis=1)
        i = int(errors.argmin())
        score = 1 - int(errors[i]) / (32 * len(frag))
        if score > best:
            best, best_offset = score, i
    for offset in range(max(0, full + 1), len(ref) - need + 1):
        partial(offset)
    return best, best_offset


def similarity_pct(reference: Fingerprint, fragment: Fingerprint) -> float:
    return to_pct(best_alignment(reference, fragment)[0])


def match_pct(
    reference: Fingerprint,
    path: Path | str,
    start_sec: float = 0,
    length_sec: float = 30,
    rates: Iterable[float] = RATES,
) -> tuple[float, float]:
    best_pct, best_rate = 0.0, 1.0
    for rate in rates:
        fragment = fingerprint(path, start_sec, length_sec, rate)
        pct = similarity_pct(reference, fragment)
        if pct > best_pct:
            best_pct, best_rate = pct, rate
        if best_pct >= 95:
            break
    return best_pct, best_rate


def duplicate_groups(fingerprints: Mapping[str, Fingerprint], threshold: float = DUPLICATE_PCT) -> list[list[str]]:
    ids = list(fingerprints)
    parent = {i: i for i in ids}

    def root(i: str) -> str:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for n, a in enumerate(ids):
        for b in ids[n + 1 :]:
            if root(a) != root(b) and similarity_pct(fingerprints[a], fingerprints[b]) >= threshold:
                parent[root(b)] = root(a)

    groups: dict[str, list[str]] = {}
    for i in ids:
        groups.setdefault(root(i), []).append(i)
    return list(groups.values())


def dedupe(
    fingerprints: Mapping[str, Fingerprint], views: Mapping[str, int | None], threshold: float = DUPLICATE_PCT
) -> dict[str, list[str]]:
    kept: dict[str, list[str]] = {}
    for group in duplicate_groups(fingerprints, threshold):
        best = max(group, key=lambda i: (views.get(i) or 0, -group.index(i)))
        kept[best] = [i for i in group if i != best]
    return kept
