"""Detectorul de fețe local: spune unde sunt fețele într-un cadru mic, fără internet.

Model: Ultra-Light-Fast-Generic-Face-Detector RFB-320 (Linzaer, licență MIT, 1,3 MB), rulat cu onnxruntime,
care e deja instalat pentru partea audio. Fișierul e în `models/`, cu licența lui alături.

Dacă onnxruntime sau modelul lipsesc, `load()` întoarce None și încadrarea merge doar pe mișcare.
Detectorul vede fețe, nu mâini sau instrumente. Nu recunoaște persoane și nu păstrează nicio imagine.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = Path(__file__).parent / "models" / "face-rfb-320.onnx"
MODEL_SHA256 = "34cd7e60aeff28744c657de7a3dc64e872d506741de66987f3426f2b79f88017"
INPUT_W, INPUT_H = 320, 240
MIN_SCORE = 0.7
NMS_IOU = 0.3


@dataclass(frozen=True)
class Face:
    """O față într-un cadru. Coordonatele sunt fracții din lățimea și înălțimea cadrului (0–1)."""

    x0: float
    y0: float
    x1: float
    y1: float
    score: float

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0


def nms(boxes: np.ndarray, scores: np.ndarray, iou: float = NMS_IOU) -> list[int]:
    """Din detecțiile care se suprapun rămâne cea mai sigură."""
    order = list(np.argsort(-scores))
    keep: list[int] = []
    while order:
        best = order.pop(0)
        keep.append(int(best))
        rest = []
        for other in order:
            x0, y0 = max(boxes[best, 0], boxes[other, 0]), max(boxes[best, 1], boxes[other, 1])
            x1, y1 = min(boxes[best, 2], boxes[other, 2]), min(boxes[best, 3], boxes[other, 3])
            inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
            area = lambda b: max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])  # noqa: E731
            union = area(boxes[best]) + area(boxes[other]) - inter
            if union <= 0 or inter / union <= iou:
                rest.append(other)
        order = rest
    return keep


class FaceDetector:
    def __init__(self, session) -> None:
        self._session = session
        self._input = session.get_inputs()[0].name

    def detect(self, frame: np.ndarray, min_score: float = MIN_SCORE) -> list[Face]:
        """Fețele dintr-un cadru RGB de 240 × 320 (înălțime × lățime)."""
        if frame.shape != (INPUT_H, INPUT_W, 3):
            raise ValueError(f"Detectorul vrea cadre de {INPUT_W} × {INPUT_H}, a primit {frame.shape}.")
        blob = ((frame.astype(np.float32) - 127.0) / 128.0).transpose(2, 0, 1)[None]
        scores, boxes = self._session.run(None, {self._input: blob})
        probs, boxes = scores[0, :, 1], boxes[0]
        mask = probs >= min_score
        probs, boxes = probs[mask], np.clip(boxes[mask], 0.0, 1.0)
        return [Face(*(float(v) for v in boxes[i]), float(probs[i])) for i in nms(boxes, probs)]


@lru_cache(maxsize=1)
def load() -> FaceDetector | None:
    """Detectorul, sau None dacă nu poate porni (lipsește onnxruntime ori fișierul modelului e altul)."""
    try:
        import onnxruntime as ort
    except ImportError:
        return None
    if not MODEL.is_file() or hashlib.sha256(MODEL.read_bytes()).hexdigest() != MODEL_SHA256:
        return None
    options = ort.SessionOptions()
    options.log_severity_level = 4
    try:
        return FaceDetector(ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"]))
    except Exception:  # un model pe care versiunea instalată nu îl poate citi: mergem fără fețe
        return None
