"""Încadrarea pe artist: un singur cadru fix 9:16 pe tot clipul, ales pe dovezi.

Reguli (cerința „Reels cu un cadru fix 9:16 pe clip”):
- cadrul nu se plimbă: o singură origine pe tot clipul;
- dovezile sunt fețele (detector local, `faces.py`) și, în lipsa lor, mișcarea adunată într-un singur loc;
- culoarea pielii adaugă cel mult 5 % la încredere și nu mută niciodată singură cadrul;
- mijlocul nu e o dovadă: când dovezile sunt slabe, rămâne tăierea la mijloc, cu starea LOW_SIGNAL;
- când subiectele nu încap în același cadru și niciunul nu e clar principal, rămâne mijlocul, cu NO_FIXED_CROP;
- corecția omului (`manual_center`) bate orice dovadă.

`decide` e calculul curat (fără ffmpeg), ușor de testat; `decide_crop` citește filmarea și îl cheamă.
Nimic de aici nu păstrează cadre sau fețe: în rezultat rămân doar numere.
"""

from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numpy as np

from . import faces as face_model
from .crop import Geometry, center_fraction, clamp_to_interval, feasible_interval, filter_chain, geometry, origin_for_target
from .faces import Face

SAMPLE_W, SAMPLE_H = face_model.INPUT_W, face_model.INPUT_H   # cadrele pentru detector (prima trecere), mișcare, culoare
WIDE_W, WIDE_H = 2 * SAMPLE_W, 2 * SAMPLE_H                    # cadrele citite din filmare: 640 × 480 (de două ori mai mari)
SAMPLE_FPS = 2
MAX_FRAMES = 120          # cel mult atâtea cadre citite, oricât de lungă e bucata (120 × 640 × 480 × 3 ≈ 110 MB)
MAX_SAMPLES = 32          # cadre trecute prin detector (8 ms fiecare)
FINE_SAMPLES = 5          # a doua trecere, pentru fețe mici: atâtea cadre × 9 bucăți, doar când prima n-a găsit nimic
MIN_KEYFRAMES = 12        # de la atâtea cadre-cheie în sus, citim doar cadrele-cheie (de ~10 ori mai repede)
MAX_KEYFRAME_GAP = 2.5    # secunde

# fețe
MIN_FACE_WIDTH = 0.015    # fracție din lățimea filmării; sub atât sunt oameni din public
BODY = 1.5                # umerii: cadrul ține cont de 1,5 lățimi de față în stânga și în dreapta feței
TIGHT = 0.75              # când umerii nu încap: fața și un sfert de lățime de fiecare parte
MIN_PRESENCE = 0.3        # fața trebuie să apară în cel puțin 30 % din cadre...
MIN_HITS = 3              # ...și în cel puțin 3
SECONDARY = 0.35          # o persoană sub 35 % din scorul celei principale nu obligă cadrul
DOMINANT = 2.0            # principalul e clar dacă are de 2 ori scorul următorului

# mișcare
MOTION_FLOOR = 0.8        # schimbare medie (din 255) a celei mai vii coloane, sub care filmarea e „nemișcată”
CUT_LEVEL = 25.0          # peste atât între două cadre e o tăietură de montaj, nu mișcare
MOTION_SHARE = 0.8        # cât din mișcare trebuie să fie în cadrul ales
MOTION_GAIN = 0.3         # ...și cu cât peste ce ar avea o mișcare împrăștiată peste tot
MOTION_STEADY = 0.7       # în câte perechi de cadre mișcarea e în același loc

COLOR_CAP = 0.05          # culoarea pielii: cel mult 5 % la încredere, niciodată singură
REVIEW_BELOW = 0.6

OK, LOW_SIGNAL, NO_FIXED_CROP, MANUAL, OFF, NOT_NEEDED = "OK", "LOW_SIGNAL", "NO_FIXED_CROP", "MANUAL", "OFF", "NOT_NEEDED"


@dataclass(frozen=True)
class Subject:
    """Cineva (sau ceva care se mișcă) de ținut în cadru. Pozițiile sunt fracții din lățimea filmării."""

    left: float
    right: float
    cx: float
    presence: float
    score: float
    kind: str = "face"
    tight_left: float | None = None    # doar fața, cu puțin loc în jur: pentru prim-planuri și doi oameni apropiați
    tight_right: float | None = None


@dataclass(frozen=True)
class CropDecision:
    """Cadrul ales, cu motivul. Se poate salva ca JSON (`to_dict`) și reface (`from_dict`)."""

    status: str
    source: str               # faces | motion | center | manual
    origin_x: int
    origin_y: int
    center: float             # mijlocul cadrului, fracție din lățimea filmării
    confidence: float
    needs_review: bool
    geometry: Geometry
    interval: tuple[int, int] | None = None   # între ce origini încap subiectele
    notes: tuple[str, ...] = ()
    evidence: dict = field(default_factory=dict)

    @property
    def filter(self) -> str:
        return filter_chain(self.geometry, self.origin_x, self.origin_y)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["geometry"] = {"src_w": self.geometry.src_w, "src_h": self.geometry.src_h,
                            "scaled_w": self.geometry.scaled_w, "scaled_h": self.geometry.scaled_h}
        data["interval"] = list(self.interval) if self.interval else None
        data["notes"] = list(self.notes)
        data["filter"] = self.filter
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "CropDecision":
        geo = geometry(data["geometry"]["src_w"], data["geometry"]["src_h"])
        return cls(status=data["status"], source=data["source"], origin_x=int(data["origin_x"]),
                   origin_y=int(data["origin_y"]), center=float(data["center"]), confidence=float(data["confidence"]),
                   needs_review=bool(data["needs_review"]), geometry=geo,
                   interval=tuple(data["interval"]) if data.get("interval") else None,
                   notes=tuple(data.get("notes", ())), evidence=dict(data.get("evidence", {})))


# ---- citirea cadrelor --------------------------------------------------------------------------------------------

def keyframe_times(src: str | Path, start_sec: float = 0.0, duration_sec: float | None = None) -> list[float]:
    """Momentele cadrelor-cheie din bucata cerută (se citesc doar pachetele, fără decodare)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags",
                          "-of", "csv=p=0", str(src)], capture_output=True, text=True, check=True).stdout
    end = start_sec + duration_sec if duration_sec else float("inf")
    times = []
    for line in out.splitlines():
        parts = line.split(",")
        if len(parts) >= 2 and "K" in parts[1]:
            try:
                t = float(parts[0])
            except ValueError:
                continue
            if start_sec <= t < end:
                times.append(t)
    return sorted(times)


def _keyframes_are_enough(times: list[float]) -> bool:
    return len(times) >= MIN_KEYFRAMES and max(np.diff(times)) <= MAX_KEYFRAME_GAP


def sample_frames(src: str | Path, start_sec: float = 0.0, duration_sec: float | None = None,
                  max_frames: int = MAX_FRAMES) -> np.ndarray:
    """Cadre mici (N × 480 × 640 × 3, RGB) din bucata [start, start + durată] a filmării, cel mult `max_frames`.

    Filmările cu cadre-cheie dese (telefon) se citesc doar din cadrele-cheie. Celelalte se decodează întregi,
    cu filtrele de calitate ale decodorului oprite (nu contează la 640 px), câte 2 cadre pe secundă sau mai rar,
    ca o bucată lungă să nu umple memoria.
    """
    try:
        keys = keyframe_times(src, start_sec, duration_sec)
    except subprocess.CalledProcessError:
        keys = []
    only_keys = _keyframes_are_enough(keys)
    span = duration_sec
    if not span:
        from .cut import probe_duration
        try:
            span = max(0.0, probe_duration(src) - start_sec)
        except (subprocess.CalledProcessError, ValueError):
            span = 0.0
    scale = f"scale={WIDE_W}:{WIDE_H}:flags=fast_bilinear"
    if only_keys:
        every = max(1, -(-len(keys) // max_frames))  # din câte în câte cadre-cheie păstrăm unul
        chain = f"select='not(mod(n\\,{every}))',{scale}" if every > 1 else scale
        video = ["-vf", chain, "-fps_mode", "passthrough"]
    else:
        fps = min(float(SAMPLE_FPS), max_frames / span) if span > 0 else float(SAMPLE_FPS)
        video = ["-vf", f"fps={fps:.4f},{scale}"]
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error"]
    args += ["-skip_frame", "nokey"] if only_keys else ["-skip_loop_filter", "all", "-skip_frame", "noref", "-flags2", "fast"]
    args += ["-ss", f"{start_sec:.3f}", "-i", str(src)]
    if duration_sec:
        args += ["-t", f"{duration_sec:.3f}"]
    args += [*video, "-an", "-frames:v", str(max_frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(args, capture_output=True, check=True).stdout
    frame = WIDE_W * WIDE_H * 3
    count = len(raw) // frame
    return np.frombuffer(raw[:count * frame], np.uint8).reshape(count, WIDE_H, WIDE_W, 3)


def coarse(frames: np.ndarray) -> np.ndarray:
    """Cadrele de 640 × 480 aduse la 320 × 240 (media fiecărui pătrat de 2 × 2), cum le vrea detectorul."""
    if frames.shape[1:3] == (SAMPLE_H, SAMPLE_W):
        return frames
    quad = frames.reshape(len(frames), SAMPLE_H, 2, SAMPLE_W, 2, 3)
    total = quad[:, :, 0, :, 0].astype(np.uint16) + quad[:, :, 0, :, 1] + quad[:, :, 1, :, 0] + quad[:, :, 1, :, 1]
    return ((total + 2) >> 2).astype(np.uint8)


# ---- dovezile ----------------------------------------------------------------------------------------------------

def detect_faces(frames: np.ndarray) -> list[list[Face]] | None:
    """Fețele din cel mult MAX_SAMPLES cadre, răspândite egal. None dacă detectorul nu poate porni.

    Primește cadrele de 640 × 480 sau pe cele deja micșorate (`coarse`), ca să nu le micșoreze de două ori.
    """
    detector = face_model.load()
    if detector is None:
        return None
    small = coarse(frames)
    picks = np.unique(np.linspace(0, len(small) - 1, min(len(small), MAX_SAMPLES)).round().astype(int)) if len(small) else []
    return [detector.detect(small[i]) for i in picks]


TILES = [(x, y) for y in (0, (WIDE_H - SAMPLE_H) // 2, WIDE_H - SAMPLE_H) for x in (0, (WIDE_W - SAMPLE_W) // 2, WIDE_W - SAMPLE_W)]


def detect_small_faces(frames: np.ndarray) -> list[list[Face]] | None:
    """A doua trecere: 9 bucăți de 320 × 240, care se suprapun, din cadrele de 640 × 480: de două ori mai mult detaliu.

    Pentru planurile largi (concert văzut din sală), unde fețele sunt prea mici pentru prima trecere.
    Fețele găsite pe două bucăți care se suprapun se unesc.
    """
    detector = face_model.load()
    if detector is None or len(frames) == 0 or frames.shape[1:3] != (WIDE_H, WIDE_W):
        return None
    picks = np.unique(np.linspace(0, len(frames) - 1, min(len(frames), FINE_SAMPLES)).round().astype(int))
    out: list[list[Face]] = []
    for i in picks:
        found = []
        for x, y in TILES:
            for f in detector.detect(np.ascontiguousarray(frames[i, y:y + SAMPLE_H, x:x + SAMPLE_W])):
                found.append(Face((x + f.x0 * SAMPLE_W) / WIDE_W, (y + f.y0 * SAMPLE_H) / WIDE_H,
                                  (x + f.x1 * SAMPLE_W) / WIDE_W, (y + f.y1 * SAMPLE_H) / WIDE_H, f.score))
        if found:
            boxes = np.array([[f.x0, f.y0, f.x1, f.y1] for f in found])
            found = [found[k] for k in face_model.nms(boxes, np.array([f.score for f in found]))]
        out.append(found)
    return out


def face_subjects(detections: list[list[Face]]) -> list[Subject]:
    """Persoanele care apar destul de des: fețele din cadre diferite, legate după poziție."""
    tracks: list[list[Face]] = []
    for found in detections:
        for face in sorted(found, key=lambda f: -f.score):
            if face.width < MIN_FACE_WIDTH:
                continue
            near = [t for t in tracks if abs(t[-1].cx - face.cx) <= max(1.5 * face.width, 0.06)]
            if near:
                min(near, key=lambda t: abs(t[-1].cx - face.cx)).append(face)
            else:
                tracks.append([face])
    total = max(1, len(detections))
    subjects = []
    for track in tracks:
        presence = len(track) / total
        if len(track) < MIN_HITS or presence < MIN_PRESENCE:
            continue
        lefts = np.array([f.cx - BODY * f.width for f in track])
        rights = np.array([f.cx + BODY * f.width for f in track])
        width = float(np.mean([f.width for f in track]))
        tight = (np.percentile([f.cx - TIGHT * f.width for f in track], 5), np.percentile([f.cx + TIGHT * f.width for f in track], 95))
        subjects.append(Subject(left=float(max(0.0, np.percentile(lefts, 5))), right=float(min(1.0, np.percentile(rights, 95))),
                                cx=float(np.median([f.cx for f in track])), presence=min(1.0, presence),
                                score=min(1.0, presence) * width,
                                tight_left=float(max(0.0, tight[0])), tight_right=float(min(1.0, tight[1]))))
    subjects.sort(key=lambda s: -s.score)
    return [s for s in subjects if s.score >= SECONDARY * subjects[0].score]


def motion_subject(frames: np.ndarray, window: float) -> tuple[Subject | None, dict]:
    """Mișcarea, dacă e adunată într-un singur loc care încape în cadru (`window` = lățimea lui, ca fracție)."""
    info: dict = {"pairs": 0}
    if len(frames) < 3 or window >= 1:
        return None, info
    gray = frames[:, ::2, ::2].astype(np.float32).mean(axis=3)
    diff = np.abs(np.diff(gray, axis=0))
    level = diff.mean(axis=(1, 2))
    diff = diff[level < CUT_LEVEL]                    # tăieturile de montaj nu sunt mișcare
    if len(diff) < 2:
        return None, info
    # ce se schimbă peste tot (lumină, tremurul camerei) nu spune unde e artistul
    diff = np.clip(diff - np.median(diff, axis=(1, 2), keepdims=True), 0, None)
    per_pair = diff.mean(axis=1)                      # perechi × coloane
    info["pairs"] = int(len(per_pair))
    peak = float(per_pair.mean(axis=0).max())         # cea mai „vie” coloană, în medie pe tot clipul
    info["peak"] = round(peak, 3)
    if peak < MOTION_FLOOR:
        return None, info
    cols = per_pair.sum(axis=0)
    w = len(cols)
    win = max(1, min(w, round(window * w)))
    sums = np.convolve(cols, np.ones(win), mode="valid")
    best = int(np.argmax(sums))
    share = float(sums[best] / cols.sum())
    x = (np.arange(w) + 0.5) / w
    active = per_pair.sum(axis=1) > 0.25 * per_pair.sum(axis=1).mean()
    centroids = (per_pair[active] @ x) / np.maximum(per_pair[active].sum(axis=1), 1e-9)
    steady = float(np.mean((centroids >= best / w) & (centroids <= (best + win) / w))) if active.any() else 0.0
    info.update(share=round(share, 3), steady=round(steady, 3), uniform=round(win / w, 3))
    if not (share >= MOTION_SHARE and share - win / w >= MOTION_GAIN and steady >= MOTION_STEADY):
        return None, info
    # cutia subiectului: miezul mișcării din fereastra aleasă (5–95 %), nu și mișcarea slabă împrăștiată în rest
    inside, xs = cols[best:best + win], x[best:best + win]
    cum = np.cumsum(inside) / inside.sum()
    left, right = float(xs[np.searchsorted(cum, 0.05)]), float(xs[min(win - 1, np.searchsorted(cum, 0.95))])
    return Subject(left=left, right=right, cx=float(inside @ xs / inside.sum()), presence=steady,
                   score=share, kind="motion"), info


def skin_mask(frames: np.ndarray) -> np.ndarray:
    """1 unde pixelul are culoarea pielii (YCbCr: Cb 77–127, Cr 133–173), altfel 0."""
    rgb = frames.astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b
    y = 0.299 * r + 0.587 * g + 0.114 * b
    return ((cb >= 77) & (cb <= 127) & (cr >= 133) & (cr <= 173) & (y > 40)).astype(np.float32)


def color_bonus(frames: np.ndarray | None, left: float, right: float) -> float:
    """Până la +5 % la încredere când culoarea pielii e mai deasă în cadrul ales decât în rest. Nu mută cadrul."""
    if frames is None or len(frames) == 0:
        return 0.0
    cols = skin_mask(frames[:, ::2, ::2]).mean(axis=(0, 1))
    w = len(cols)
    lo, hi = int(max(0, left * w)), int(min(w, max(left * w + 1, right * w)))
    inside, total = cols[lo:hi].mean(), cols.mean()
    if total <= 0 or inside <= total:
        return 0.0
    return float(min(COLOR_CAP, COLOR_CAP * (inside - total) / max(inside, 1e-9)))


# ---- hotărârea ---------------------------------------------------------------------------------------------------

def _centered(geo: Geometry, status: str, source: str = "center", notes: tuple[str, ...] = (), evidence: dict | None = None,
              review: bool = False) -> CropDecision:
    return CropDecision(status=status, source=source, origin_x=geo.center_x, origin_y=geo.center_y,
                        center=center_fraction(geo, geo.center_x), confidence=0.0, needs_review=review,
                        geometry=geo, notes=notes, evidence=evidence or {})


def manual_decision(geo: Geometry, center: float) -> CropDecision:
    """Cadrul pus de om: `center` e fracția din lățimea filmării unde vrea mijlocul cadrului."""
    if not 0 <= center <= 1:
        raise ValueError("Centrul cadrului e o fracție între 0 (stânga) și 1 (dreapta).")
    origin = origin_for_target(geo, center * geo.src_w)
    notes = ("CLAMPED",) if abs(center_fraction(geo, origin) - center) > 0.005 and geo.wide else ()
    return CropDecision(status=MANUAL, source="manual", origin_x=origin, origin_y=geo.center_y,
                        center=center_fraction(geo, origin), confidence=1.0, needs_review=False, geometry=geo, notes=notes)


def decide(geo: Geometry, detections: list[list[Face]] | None, frames: np.ndarray | None = None) -> CropDecision:
    """Cadrul fix pentru o filmare, din fețele găsite în cadre (`detections`) și, în lipsa lor, din mișcare."""
    evidence: dict = {"samples": 0 if frames is None else int(len(frames)),
                      "face_samples": 0 if detections is None else len(detections),
                      "detector": detections is not None}
    if not geo.wide:
        return _centered(geo, NOT_NEEDED, evidence=evidence)

    subjects = face_subjects(detections) if detections else []
    notes: list[str] = []
    if not subjects and frames is not None:
        moving, info = motion_subject(frames, geo.out_w / geo.scaled_w)
        evidence["motion"] = info
        subjects = [moving] if moving else []
    if not subjects:
        return _centered(geo, LOW_SIGNAL, evidence=evidence)

    def boxes(items: list[Subject], tight: bool = False) -> list[tuple[float, float]]:
        if tight:
            return [((s.left if s.tight_left is None else s.tight_left) * geo.scaled_w,
                     (s.right if s.tight_right is None else s.tight_right) * geo.scaled_w) for s in items]
        return [(s.left * geo.scaled_w, s.right * geo.scaled_w) for s in items]

    # întâi toți, cu umeri; apoi toți, doar fețele; apoi doar principalul, dacă e clar principal
    primary = subjects[0]
    dominant = len(subjects) == 1 or primary.score >= DOMINANT * subjects[1].score
    tries = [(subjects, False, None), (subjects, True, "TIGHT")]
    if len(subjects) > 1 and dominant:
        tries += [([primary], False, "SECONDARY_OUT"), ([primary], True, "SECONDARY_OUT")]
    kept, interval = subjects, None
    for items, tight, note in tries:
        interval = feasible_interval(boxes(items, tight), geo)
        if interval is not None:
            kept = items
            notes += [n for n in (note, "TIGHT" if tight and note != "TIGHT" else None) if n]
            break
    evidence["subjects"] = [{"kind": s.kind, "cx": round(s.cx, 4), "left": round(s.left, 4), "right": round(s.right, 4),
                             "presence": round(s.presence, 3)} for s in subjects]
    if interval is None:
        return _centered(geo, NO_FIXED_CROP, notes=tuple(notes), evidence=evidence, review=True)

    target = primary.cx if len(kept) == 1 else (min(s.left for s in kept) + max(s.right for s in kept)) / 2
    origin = clamp_to_interval(origin_for_target(geo, target * geo.src_w), interval)
    left, right = origin / geo.scaled_w, (origin + geo.out_w) / geo.scaled_w
    bonus = color_bonus(frames, left, right)
    evidence["color_bonus"] = round(bonus, 4)
    base = 0.55 + 0.4 * primary.presence if primary.kind == "face" else 0.3 + 0.3 * primary.score
    confidence = round(min(1.0, base + bonus), 3)
    review = "SECONDARY_OUT" in notes or primary.kind != "face" or confidence < REVIEW_BELOW
    return CropDecision(status=OK, source="faces" if primary.kind == "face" else "motion", origin_x=origin,
                        origin_y=geo.center_y, center=center_fraction(geo, origin), confidence=confidence,
                        needs_review=review, geometry=geo, interval=interval, notes=tuple(notes), evidence=evidence)


def decide_crop(src: str | Path, start_sec: float = 0.0, duration_sec: float | None = None, *, mode: str = "artist",
                manual_center: float | None = None, size: tuple[int, int] | None = None) -> CropDecision:
    """Cadrul fix pentru bucata [start, start + durată] din `src`.

    `mode="mijloc"` oprește analiza (tăierea de dinainte). `manual_center` e corecția omului și bate tot.
    Orice eroare la citirea filmării duce la mijloc cu LOW_SIGNAL: clipul se face oricum.
    """
    from .cut import probe_size

    geo = geometry(*(size or probe_size(src)))
    if manual_center is not None:
        return manual_decision(geo, manual_center)
    if mode == "mijloc":
        return _centered(geo, OFF)
    if not geo.wide:
        return _centered(geo, NOT_NEEDED)
    try:
        frames = sample_frames(src, start_sec, duration_sec)
    except (subprocess.CalledProcessError, ValueError, OSError) as err:
        return _centered(geo, LOW_SIGNAL, notes=("READ_ERROR",), evidence={"error": type(err).__name__})
    if len(frames) == 0:
        return _centered(geo, LOW_SIGNAL, notes=("NO_FRAMES",))
    small = coarse(frames)
    detections = detect_faces(small)
    if detections is not None and not face_subjects(detections):
        fine = detect_small_faces(frames)
        if fine and face_subjects(fine):
            decision = decide(geo, fine, small)
            return replace(decision, notes=decision.notes + ("SMALL_FACES",),
                           evidence={**decision.evidence, "fine_pass": True})
    return decide(geo, detections, small)


def subject_center(src: str | Path, out_w: int = 1080, out_h: int = 1920, start_sec: float = 0.0,
                   duration_sec: float | None = None) -> float:
    """Unde ajunge mijlocul cadrului (0 = stânga, 1 = dreapta). Păstrat pentru codul mai vechi."""
    return decide_crop(src, start_sec, duration_sec).center
