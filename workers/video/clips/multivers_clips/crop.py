"""Geometria cadrului fix 9:16: unde se taie o filmare ca să umple 1080 × 1920.

Totul se calculează în pixelii filmării deja scalate (după `scale`), ca să fie aceleași numere ca în ffmpeg.
Lanțul de referință, pentru o filmare 1920 × 1080 cu artistul la x = 360:

    scale=-2:1920:flags=lanczos,setsar=1,crop=1080:1920:100:0,format=yuv420p

Originile de referință pe 1920 × 1080: ținta x = 360 → 100, x = 960 → 1166, x = 1560 → 2234.
Originea e mereu pară (yuv420p are culoarea la jumătate de rezoluție; ffmpeg ar rotunji singur în jos).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

OUT_W, OUT_H = 1080, 1920


def _even(value: float) -> int:
    """Cel mai apropiat număr par (ca `-2` din filtrul scale)."""
    return 2 * int(math.floor(value / 2 + 0.5))


@dataclass(frozen=True)
class Geometry:
    """Filmarea după scalare și cât loc de mișcare are cadrul."""

    src_w: int
    src_h: int
    scaled_w: int
    scaled_h: int
    out_w: int = OUT_W
    out_h: int = OUT_H

    @property
    def wide(self) -> bool:
        """Filmarea e mai lată decât cadrul: se taie din stânga și din dreapta."""
        return self.scaled_w > self.out_w

    @property
    def scale(self) -> float:
        """Cu cât se înmulțește un x din filmare ca să ajungă în filmarea scalată."""
        return self.scaled_w / self.src_w

    @property
    def max_x(self) -> int:
        return self.scaled_w - self.out_w

    @property
    def max_y(self) -> int:
        return self.scaled_h - self.out_h

    @property
    def center_x(self) -> int:
        return _floor_even(self.max_x / 2)

    @property
    def center_y(self) -> int:
        return _floor_even(self.max_y / 2)


def _floor_even(value: float) -> int:
    return 2 * int(math.floor(value / 2))


def _ceil_even(value: float) -> int:
    return 2 * int(math.ceil(value / 2))


def geometry(src_w: int, src_h: int, out_w: int = OUT_W, out_h: int = OUT_H) -> Geometry:
    """Dimensiunile după scalare: filmarea umple cadrul, iar ce depășește se taie."""
    if src_w <= 0 or src_h <= 0:
        raise ValueError("Clipul nu are dimensiuni valide.")
    if src_w * out_h >= src_h * out_w:  # cel puțin la fel de lată ca 9:16: înălțimea devine 1920
        return Geometry(src_w, src_h, max(out_w, _even(src_w * out_h / src_h)), out_h, out_w, out_h)
    return Geometry(src_w, src_h, out_w, max(out_h, _even(src_h * out_w / src_w)), out_w, out_h)


def origin_for_target(geo: Geometry, target_x: float) -> int:
    """Originea cadrului care pune `target_x` (pixel din filmarea originală) la mijlocul lui, oprită la margini."""
    if not geo.wide:
        return 0
    exact = target_x * geo.out_h / geo.src_h - geo.out_w / 2
    return min(max(_even(exact), 0), geo.max_x)


def feasible_interval(boxes: list[tuple[float, float]], geo: Geometry) -> tuple[int, int] | None:
    """Între ce origini încap toate subiectele în același cadru fix.

    `boxes` sunt (stânga, dreapta) în pixelii filmării scalate. Cu C = lățimea cadrului și W = lățimea scalată:

        leftMin = max(0, max(R − C))        leftMax = min(W − C, min(L))

    Întoarce (leftMin, leftMax) rotunjite la numere pare spre interior sau None când nu există un astfel de cadru.
    """
    if not boxes:
        return (0, geo.max_x)
    left_min = max(0.0, max(right - geo.out_w for _, right in boxes))
    left_max = min(float(geo.max_x), min(left for left, _ in boxes))
    lo, hi = _ceil_even(left_min), _floor_even(left_max)
    return (lo, hi) if lo <= hi else None


def clamp_to_interval(origin: int, interval: tuple[int, int]) -> int:
    return min(max(origin, interval[0]), interval[1])


def filter_chain(geo: Geometry, origin_x: int | None = None, origin_y: int | None = None) -> str:
    """Lanțul ffmpeg pentru cadrul ales. Fără origine, cadrul stă la mijloc."""
    x = geo.center_x if origin_x is None else origin_x
    y = geo.center_y if origin_y is None else origin_y
    if not 0 <= x <= geo.max_x or not 0 <= y <= geo.max_y:
        raise ValueError(f"Cadrul ({x}, {y}) iese din filmare (maxim {geo.max_x}, {geo.max_y}).")
    scale = f"scale=-2:{geo.out_h}" if geo.scaled_h == geo.out_h else f"scale={geo.out_w}:-2"
    return f"{scale}:flags=lanczos,setsar=1,crop={geo.out_w}:{geo.out_h}:{x}:{y},format=yuv420p"


def center_fraction(geo: Geometry, origin_x: int) -> float:
    """Mijlocul cadrului ca fracție din lățimea filmării (0 = stânga, 1 = dreapta)."""
    return (origin_x + geo.out_w / 2) / geo.scaled_w
