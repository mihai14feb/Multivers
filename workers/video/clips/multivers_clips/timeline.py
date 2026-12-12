"""Linia de timp cu dovezi a unei înregistrări: ce se aude, ce se vede și cât de siguri suntem.

Dintr-o înregistrare cu sunetul ei (concert, interviu) scoatem:
- bucăți (`Span`): vorbire, muzică, liniște sau „nesigur”, fiecare cu încrederea ei;
- limite (`Boundary`): locurile unde se poate tăia curat (schimbarea vorbire/muzică, pauze, schimbări de
  intensitate în muzică, tăieturi de montaj în imagine);
- niveluri (`levels`): cât de tare e sunetul, din jumătate în jumătate de secundă.

Nu avem transcriere (nu există în proiect), deci „vorbire” înseamnă aici „sună a vorbire”: multe pauze scurte
și treceri dese între sunete cu voce și fără. E o estimare; ce nu e clar rămâne „nesigur” și nu se alege singur.

Unde începe și unde se termină un moment: limita dintre două bucăți se pune în pauza dintre ele, cu puțin înainte
de primul sunet al bucății următoare (ca prima silabă sau primul beat să rămână întregi) și după ce s-a stins
coada sunetului dinainte. Fără pauză, limita se pune pe cel mai apropiat atac și e marcată ca mai slabă.
"""

from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

SR = 16000
FRAME, HOP = 400, 160             # 25 ms, din 10 în 10 ms
HOP_SEC = HOP / SR
WINDOW_SEC, STEP_SEC = 2.0, 0.5   # fereastra pe care hotărâm vorbire / muzică
SILENCE_DB = -30.0                # față de nivelul tare al înregistrării
MIN_PAUSE_SEC = 0.25
MIN_SPAN_SEC = 3.0                # bucățile mai scurte se lipesc de vecina lor
PRE_ROLL_SEC, TAIL_SEC = 0.12, 0.25
SECTION_DB = 4.0                  # schimbare de intensitate care desparte două părți ale aceleiași piese
SPEECH, MUSIC, SILENCE, UNCERTAIN = "speech", "music", "silence", "uncertain"


@dataclass(frozen=True)
class Span:
    start: float
    end: float
    kind: str
    confidence: float = 1.0

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass(frozen=True)
class Boundary:
    time: float
    kind: str          # class | pause | section | scene
    strength: float = 1.0


@dataclass
class Timeline:
    duration: float
    spans: list[Span] = field(default_factory=list)
    boundaries: list[Boundary] = field(default_factory=list)
    levels: list[tuple[float, float, float]] = field(default_factory=list)  # (început, sfârșit, nivel 0–1)
    notes: list[str] = field(default_factory=list)

    def energy(self, start: float, end: float) -> float:
        """Nivelul mediu al sunetului în [start, end), 0–1."""
        total = weight = 0.0
        for a, b, level in self.levels:
            overlap = min(b, end) - max(a, start)
            if overlap > 0:
                total, weight = total + level * overlap, weight + overlap
        return total / weight if weight else 0.0

    def near_boundary(self, time: float, tolerance: float = 0.35) -> Boundary | None:
        if time <= tolerance or time >= self.duration - tolerance:
            return Boundary(min(max(time, 0.0), self.duration), "edge")
        near = [b for b in self.boundaries if abs(b.time - time) <= tolerance]
        return max(near, key=lambda b: b.strength) if near else None

    def to_dict(self) -> dict:
        return {"duration": self.duration, "spans": [asdict(s) for s in self.spans],
                "boundaries": [asdict(b) for b in self.boundaries], "levels": [list(v) for v in self.levels],
                "notes": list(self.notes)}

    @classmethod
    def from_dict(cls, data: dict) -> "Timeline":
        return cls(duration=float(data["duration"]), spans=[Span(**s) for s in data.get("spans", [])],
                   boundaries=[Boundary(**b) for b in data.get("boundaries", [])],
                   levels=[tuple(v) for v in data.get("levels", [])], notes=list(data.get("notes", [])))


# ---- sunetul -----------------------------------------------------------------------------------------------------

def read_audio(path: str | Path) -> np.ndarray:
    """Sunetul înregistrării, mono, 16 kHz. Șir gol dacă fișierul nu are sunet."""
    done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1",
                           "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(done.stdout, np.float32) if done.returncode == 0 else np.zeros(0, np.float32)


def frame_features(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Tăria (RMS) și trecerile prin zero, din 10 în 10 ms."""
    if len(y) < FRAME:
        return np.zeros(0), np.zeros(0)
    count = 1 + (len(y) - FRAME) // HOP
    rms, zcr = np.empty(count), np.empty(count)
    for a in range(0, count, 20000):  # pe bucăți, ca o înregistrare de o oră să nu umple memoria
        idx = np.arange(FRAME)[None, :] + HOP * np.arange(a, min(count, a + 20000))[:, None]
        frames = y[idx]
        rms[a:a + len(frames)] = np.sqrt((frames ** 2).mean(axis=1))
        zcr[a:a + len(frames)] = (np.abs(np.diff(np.signbit(frames).astype(np.int8), axis=1)) > 0).mean(axis=1)
    return rms, zcr


def silence_mask(rms: np.ndarray) -> np.ndarray:
    loud = np.percentile(rms, 95) if len(rms) else 0.0
    return rms < max(loud * 10 ** (SILENCE_DB / 20), 1e-4)


def pauses(silent: np.ndarray, min_sec: float = MIN_PAUSE_SEC) -> list[tuple[float, float]]:
    """Golurile de liniște de cel puțin `min_sec`, ca (început, sfârșit) în secunde."""
    out, start = [], None
    for i, quiet in enumerate(np.append(silent, False)):
        if quiet and start is None:
            start = i
        elif not quiet and start is not None:
            if (i - start) * HOP_SEC >= min_sec:
                out.append((start * HOP_SEC, i * HOP_SEC))
            start = None
    return out


def speech_score(rms: np.ndarray, zcr: np.ndarray, silent: np.ndarray) -> tuple[float, float]:
    """Cât „sună a vorbire” o fereastră (0–1) și cât din ea are sunet.

    Vorbirea are multe cadre slabe între silabe și sare des între sunete cu voce și fără (treceri prin zero foarte
    diferite de la un cadru la altul). Muzica ține sunetul și are treceri prin zero mai stabile.
    """
    active = ~silent
    if active.mean() < 0.2:
        return 0.0, float(active.mean())
    low = float((rms < 0.25 * np.percentile(rms, 90)).mean())
    spread = float(zcr[active].std()) if active.sum() > 5 else 0.0
    score = 0.6 * min(1.0, low / 0.2) + 0.4 * min(1.0, max(0.0, spread - 0.03) / 0.06)
    return score, float(active.mean())


def classify(rms: np.ndarray, zcr: np.ndarray) -> tuple[list[str], list[float]]:
    """Eticheta fiecărei ferestre (din 0,5 în 0,5 s) și încrederea ei."""
    silent = silence_mask(rms)
    win, step = round(WINDOW_SEC / HOP_SEC), round(STEP_SEC / HOP_SEC)
    labels, confidence = [], []
    for a in range(0, max(1, len(rms) - win + 1), step):
        score, active = speech_score(rms[a:a + win], zcr[a:a + win], silent[a:a + win])
        if active < 0.2:
            labels.append(SILENCE), confidence.append(1.0 - active)
        elif score >= 0.6:
            labels.append(SPEECH), confidence.append(min(0.85, 0.5 + score / 2))  # fără transcriere: cel mult 0,85
        elif score <= 0.3:
            labels.append(MUSIC), confidence.append(min(0.85, 1.0 - score))
        else:
            labels.append(UNCERTAIN), confidence.append(0.4)
    return labels, confidence


def _smooth(labels: list[str], width: int = 5) -> list[str]:
    """Eticheta cea mai deasă din jur: o fereastră rătăcită nu rupe o bucată."""
    half, out = width // 2, []
    for i in range(len(labels)):
        near = labels[max(0, i - half):i + half + 1]
        out.append(max(set(near), key=lambda k: (near.count(k), k == labels[i])))
    return out


def spans_from_labels(labels: list[str], confidence: list[float], duration: float) -> list[Span]:
    """Bucățile din etichete; cele mai scurte de MIN_SPAN_SEC se lipesc de vecina mai lungă."""
    labels = _smooth(labels)
    raw: list[list] = []  # [start, end, kind, suma încrederii, câte]
    for i, kind in enumerate(labels):
        start = 0.0 if i == 0 else i * STEP_SEC + (WINDOW_SEC - STEP_SEC) / 2
        end = duration if i == len(labels) - 1 else (i + 1) * STEP_SEC + (WINDOW_SEC - STEP_SEC) / 2
        if raw and raw[-1][2] == kind:
            raw[-1][1], raw[-1][3], raw[-1][4] = end, raw[-1][3] + confidence[i], raw[-1][4] + 1
        else:
            raw.append([start, end, kind, confidence[i], 1])
    changed = True
    while changed and len(raw) > 1:
        changed = False
        for i, item in enumerate(raw):
            if item[1] - item[0] < MIN_SPAN_SEC:
                neighbours = [j for j in (i - 1, i + 1) if 0 <= j < len(raw)]
                target = max(neighbours, key=lambda j: raw[j][1] - raw[j][0])
                raw[target][0], raw[target][1] = min(raw[target][0], item[0]), max(raw[target][1], item[1])
                raw.pop(i)
                changed = True
                break
        merged: list[list] = []
        for item in raw:  # două vecine de același fel devin una
            if merged and merged[-1][2] == item[2]:
                merged[-1][1], merged[-1][3], merged[-1][4] = item[1], merged[-1][3] + item[3], merged[-1][4] + item[4]
            else:
                merged.append(item)
        raw = merged
    return [Span(round(min(max(a, 0.0), duration), 2), round(min(b, duration), 2), kind, round(c / n, 2))
            for a, b, kind, c, n in raw if min(b, duration) > a]


def refine_boundary(time: float, gaps: list[tuple[float, float]], rms: np.ndarray, reach: float = 1.5) -> tuple[float, float]:
    """Mută o limită aproximativă într-un loc curat. Întoarce (momentul, tăria limitei 0–1).

    Dacă e o pauză aproape: după coada sunetului dinainte și cu PRE_ROLL_SEC înaintea sunetului următor.
    Altfel: pe cel mai apropiat atac (unde sunetul crește brusc), cu tărie mai mică.
    """
    near = [g for g in gaps if g[0] - reach <= time <= g[1] + reach]
    if near:
        start, end = min(near, key=lambda g: abs((g[0] + g[1]) / 2 - time))
        earliest = start + min(TAIL_SEC, (end - start) / 2)
        return round(min(max(end - PRE_ROLL_SEC, earliest), end), 2), 1.0
    lo, hi = max(1, int((time - 0.75) / HOP_SEC)), min(len(rms) - 1, int((time + 0.75) / HOP_SEC))
    if hi > lo:
        rise = np.diff(rms[lo - 1:hi + 1])
        return round(max(0.0, (lo + int(np.argmax(rise))) * HOP_SEC - 0.03), 2), 0.7
    return round(time, 2), 0.5


def change_point(db: np.ndarray, center: int, reach_sec: float = 1.0, half_sec: float = 1.0) -> int:
    """Cadrul din jurul lui `center` unde nivelul (în dB) se schimbă cel mai tare între secunda dinainte și cea de după."""
    half, reach = round(half_sec / HOP_SEC), round(reach_sec / HOP_SEC)
    total = np.concatenate([[0.0], np.cumsum(db)])
    lo, hi = max(half, center - reach), min(len(db) - half, center + reach)
    if hi <= lo:
        return center
    idx = np.arange(lo, hi)
    delta = np.abs((total[idx + half] - total[idx]) - (total[idx] - total[idx - half]))
    return int(idx[int(np.argmax(delta))])


def section_boundaries(rms: np.ndarray, spans: list[Span], gaps: list[tuple[float, float]]) -> list[Boundary]:
    """Locurile din interiorul unei piese unde intensitatea se schimbă mult (refren → strofă).

    Doar în muzică: în vorbire, locurile curate sunt pauzele.
    """
    out: list[Boundary] = []
    half = round(4.0 / HOP_SEC)
    floor = max(float(np.percentile(rms, 95)) * 10 ** (SILENCE_DB / 20), 1e-6)  # liniștea nu e „o parte mai înceată”
    db = 20 * np.log10(np.maximum(rms, floor))
    total = np.concatenate([[0.0], np.cumsum(db)])
    step = round(STEP_SEC / HOP_SEC)
    for span in spans:
        if span.kind != MUSIC or span.duration < 16:
            continue
        a, b = int(span.start / HOP_SEC) + half, min(len(rms), int(span.end / HOP_SEC)) - half
        points = list(range(a, b, step))
        delta = [abs((total[i + half] - total[i]) - (total[i] - total[i - half])) / half for i in points]
        for k, value in enumerate(delta):
            if value >= SECTION_DB and value == max(delta[max(0, k - 8):k + 9]):
                near = [g for g in gaps if g[0] - 0.75 <= points[k] * HOP_SEC <= g[1] + 0.75]
                if near:
                    time, _ = refine_boundary(points[k] * HOP_SEC, gaps, rms, reach=0.75)
                else:
                    time = round(change_point(db, points[k]) * HOP_SEC, 2)
                if span.start + 4 <= time <= span.end - 4:
                    out.append(Boundary(time, "section", round(float(min(1.0, value / 12)), 2)))
    return out


# ---- imaginea ----------------------------------------------------------------------------------------------------

SCENE_W, SCENE_H, SCENE_FPS = 64, 36, 2
SCENE_CUT = 25.0  # schimbare medie (din 255) între două cadre de la care e tăietură de montaj


def scene_boundaries(path: str | Path, duration: float) -> tuple[list[Boundary], str | None]:
    """Tăieturile de montaj, din cadre foarte mici (64 × 36, gri, 2 pe secundă: o oră încape în 16 MB).

    Dacă imaginea nu se poate citi, întoarce o notă în locul lor.
    """
    done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-skip_loop_filter", "all", "-skip_frame", "noref",
                           "-flags2", "fast", "-i", str(path), "-an",
                           "-vf", f"fps={SCENE_FPS},scale={SCENE_W}:{SCENE_H}:flags=fast_bilinear,format=gray",
                           "-f", "rawvideo", "-"], capture_output=True)
    count = len(done.stdout) // (SCENE_W * SCENE_H)
    if done.returncode != 0 or count < 2:
        return [], "NO_PICTURE"
    gray = np.frombuffer(done.stdout[:count * SCENE_W * SCENE_H], np.uint8).reshape(count, SCENE_H, SCENE_W).astype(np.float32)
    level = np.abs(np.diff(gray, axis=0)).mean(axis=(1, 2))
    return [Boundary(round(min(duration, (i + 1) / SCENE_FPS), 2), "scene", round(float(min(1.0, value / (2 * SCENE_CUT))), 2))
            for i, value in enumerate(level) if value >= SCENE_CUT], None


# ---- totul la un loc ---------------------------------------------------------------------------------------------

def timeline_from_audio(y: np.ndarray, duration: float | None = None) -> Timeline:
    duration = round(len(y) / SR if duration is None else duration, 2)
    rms, zcr = frame_features(y)
    if len(rms) == 0:
        return Timeline(duration, [Span(0.0, duration, UNCERTAIN, 0.0)] if duration else [], notes=["NO_AUDIO"])
    labels, confidence = classify(rms, zcr)
    spans = spans_from_labels(labels, confidence, duration)
    gaps = pauses(silence_mask(rms))
    boundaries: list[Boundary] = []
    fixed: list[Span] = []
    start = 0.0
    for i, span in enumerate(spans):  # limitele dintre bucăți, mutate în locuri curate
        end = duration
        if i < len(spans) - 1:
            end, strength = refine_boundary(span.end, gaps, rms)
            end = min(max(end, start + 0.5), duration)
            boundaries.append(Boundary(end, "class", strength))
        fixed.append(Span(start, end, span.kind, span.confidence))
        start = end
    boundaries += section_boundaries(rms, fixed, gaps)
    edges = {round(b.time, 1) for b in boundaries}
    boundaries += [Boundary(round(min(max(e - PRE_ROLL_SEC, s + min(TAIL_SEC, (e - s) / 2)), e), 2), "pause",
                            round(min(1.0, 0.3 + (e - s)), 2))
                   for s, e in gaps if e - s >= 0.4 and round(e - PRE_ROLL_SEC, 1) not in edges]
    loud = max(float(np.percentile(rms, 95)), 1e-6)
    step = round(STEP_SEC / HOP_SEC)
    levels = [(round(a * HOP_SEC, 2), round(min(duration, (a + step) * HOP_SEC), 2),
               round(float(min(1.0, rms[a:a + step].mean() / loud)), 3)) for a in range(0, len(rms), step)]
    notes = ["NO_TRANSCRIPT"] + (["UNCERTAIN_PARTS"] if any(s.kind == UNCERTAIN for s in fixed) else [])
    return Timeline(duration, fixed, sorted(boundaries, key=lambda b: b.time), levels, notes)


def build_timeline(path: str | Path, with_picture: bool = True) -> Timeline:
    """Linia de timp a unei înregistrări cu sunetul ei."""
    from .cut import probe_duration

    duration = probe_duration(path)
    timeline = timeline_from_audio(read_audio(path), duration)
    if with_picture:
        scenes, note = scene_boundaries(path, duration)
        timeline.boundaries = sorted(timeline.boundaries + scenes, key=lambda b: b.time)
        if note:
            timeline.notes.append(note)
    return timeline
