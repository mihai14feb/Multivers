"""Măsoară recunoașterea unor transformări cunoscute ale masterului local."""

import math
import os
import platform
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / "data" / "rampampam" / "Minelli - Rampampam.flac"
RAPORT = ROOT / "docs" / "echipa" / "radar" / "PROBA.md"
DURATA = 24
RATA = 48_000

sys.path.insert(0, str(ROOT / "workers" / "radar"))
sys.path.insert(0, str(ROOT / "packages" / "contracts"))
if __name__ == "__main__":
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["PATH"] = str(ROOT / ".tools" / "ffmpeg" / "bin") + os.pathsep + os.environ["PATH"]

from multivers_radar.audio import AUDIO_MIN_PCT, AUDIO_OTHER_PCT, confirmed_by_audio, other_recording, score_tag
from multivers_radar.match import ffmpeg_path
from multivers_radar.speed import Match, best_match, reference_file


@dataclass(frozen=True)
class Proba:
    nume: str
    start: int
    tempo: float
    inaltime: float
    efect: str = ""

    def filtre(self) -> str:
        filtre = [f"aresample={RATA}"]
        if self.inaltime != 1:
            filtre.extend([f"asetrate={round(RATA * self.inaltime)}", f"aresample={RATA}"])
        if self.tempo != self.inaltime:
            filtre.append(f"atempo={self.tempo / self.inaltime:.9f}")
        if self.efect:
            filtre.append(self.efect)
        return ",".join(filtre)


PROBE = [
    Proba("Recodare simplă", 7, 1, 1),
    Proba("Accelerare", 33, 1.173, 1.173),
    Proba("Încetinire cu ecouri scurte", 65, 0.837, 0.837, "aecho=0.7:0.65:33|59|91:0.3|0.2|0.15"),
    Proba("Bas accentuat", 89, 1, 1, "volume=-9dB,bass=g=9:f=95"),
    Proba("Tempo crescut, ton păstrat", 116, 1.127, 1),
    Proba("Ton ridicat, tempo păstrat", 151, 1, 1.05946),
]


def genereaza(proba: Proba, destinatie: Path) -> None:
    subprocess.run([
        ffmpeg_path(), "-v", "error", "-nostdin", "-threads", "1", "-filter_threads", "1",
        "-ss", str(proba.start), "-i", str(MASTER), "-map", "0:a:0", "-map_metadata", "-1",
        "-af", proba.filtre(), "-t", str(DURATA), "-ac", "2", "-c:a", "libopus", "-b:a", "64k",
        str(destinatie),
    ], check=True)


def erori(proba: Proba, rezultat: Match) -> tuple[float, float]:
    tempo_pct = abs(rezultat.tempo / proba.tempo - 1) * 100
    centi = abs(1200 * math.log2(rezultat.pitch / proba.inaltime))
    return tempo_pct, centi


def numar(valoare: float, zecimale: int = 2) -> str:
    return f"{valoare:.{zecimale}f}".replace(".", ",")


def rand(proba: Proba, rezultat: Match, secunde: float) -> str:
    tempo_pct, centi = erori(proba, rezultat)
    verdict = "incert"
    if confirmed_by_audio(rezultat.pct):
        verdict = "confirmat"
    elif other_recording(rezultat.pct):
        verdict = "respins"
    return (
        f"| {proba.nume} | {proba.start} | {numar(proba.tempo, 4)} / {numar(rezultat.tempo, 4)} "
        f"| {numar(proba.inaltime, 4)} / {numar(rezultat.pitch, 4)} | {numar(tempo_pct)} % | {numar(centi, 1)} "
        f"| {numar(rezultat.pct, 1)} % | {verdict} | {numar(secunde)} |"
    )


def main() -> None:
    if not MASTER.is_file():
        sys.exit(f"Lipsește masterul local {MASTER.name}.")
    ffmpeg = subprocess.check_output([ffmpeg_path(), "-version"], text=True).split()[2]
    inceput = perf_counter()
    referinta = reference_file(MASTER)
    timp_master = perf_counter() - inceput
    randuri = []
    confirmate = 0
    with tempfile.TemporaryDirectory(prefix="multivers-proba-") as tmp:
        for i, proba in enumerate(PROBE):
            fragment = Path(tmp) / f"{i}.webm"
            genereaza(proba, fragment)
            pornire = perf_counter()
            rezultat = best_match(referinta, fragment, speed_hint=None, length_sec=DURATA)
            randuri.append(rand(proba, rezultat, perf_counter() - pornire))
            confirmate += confirmed_by_audio(rezultat.pct)
            print(f"Proba {i + 1}/{len(PROBE)} - {numar(rezultat.pct, 1)} %", flush=True)

    total = perf_counter() - inceput
    text = [
        "# Radar · probă controlată pe „Rampampam” de Minelli",
        "",
        f"**{confirmate} din {len(PROBE)} fragmente confirmate** prin amprenta audio a aceluiași master. "
        f"Pragul de confirmare este {AUDIO_MIN_PCT:g} %. Sub {AUDIO_OTHER_PCT:g} % Radarul respinge fragmentul. "
        "Între praguri rezultatul rămâne incert.",
        "",
        "Toate fragmentele provin din aceeași înregistrare. Proba măsoară recunoașterea după transformări controlate. "
        "Rata de alarme false și rezultatele pe încărcări YouTube necesită evaluări separate. "
        "Aceste fragmente nu intră în cifrele Radarului sau în verdictele de ascultare directă.",
        "",
        "## Rezultate",
        "",
        "Pentru tempo și înălțime, prima valoare este factorul aplicat și a doua este estimarea Radarului. "
        "Erorile sunt absolute. Un semiton are 100 de cenți. Timpul pe rând măsoară doar identificarea.",
        "",
        "| Transformare | Start (s) | Tempo | Înălțime | Eroare tempo | Eroare (cenți) | Scor brut | Verdict | Timp (s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |",
        *randuri,
        "",
        "## Reproducere",
        "",
        "Din rădăcina proiectului, cu mediul Radar activ și FFmpeg cu Chromaprint și libopus instalat, "
        "rulează `python scripts/radar/proba.py`. Fișierul local este `data/rampampam/Minelli - Rampampam.flac`.",
        "",
        f"- {platform.system()} {platform.release()}, Python {platform.python_version()}, FFmpeg {ffmpeg}, "
        f"amprenta `{score_tag(referinta)}`.",
        f"- Fragmente de {DURATA} s, generate pe rând în directorul temporar, recodate WebM Opus stereo la 64 kb/s. "
        "Ecourile scurte simulează reverberația prin întârzieri de 33, 59 și 91 ms. Basul crește cu 9 dB la 95 Hz.",
        "- `reference_file` folosește piesa integrală. `best_match` primește doar referința și fragmentul, "
        "fără indicii despre viteză, poziție ori titlu.",
        f"- Pregătirea masterului a durat {numar(timp_master)} s. Durata totală cu generarea fragmentelor și "
        f"identificarea lor a fost de {numar(total)} s.",
    ]
    RAPORT.parent.mkdir(parents=True, exist_ok=True)
    RAPORT.write_text("\n".join(text) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
