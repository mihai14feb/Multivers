"""Verifică în fiecare cadru al unui clip randat că hook-ul și caption-ul sunt pe ecran.

Folosire: python3 scripts/check-flicker.py out/hook-mare.mp4 [primul_cadru_verificat]
Caută culoarea barelor (chihlimbar) în caption și textul alb-cald în zona hook-ului.
"""
import subprocess
import sys

import numpy as np

path = sys.argv[1]
first = int(sys.argv[2]) if len(sys.argv) > 2 else 45
W, H = 270, 480  # sfert de rezoluție, destul pentru verificare
raw = subprocess.run(
    ["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
    check=True, capture_output=True,
).stdout
frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.int16)

bad = []
for i, f in enumerate(frames):
    if i < first:
        continue
    hook = f[int(H * 0.11):int(H * 0.40), int(W * 0.06):int(W * 0.94)]
    white = ((hook[..., 0] > 225) & (hook[..., 1] > 215) & (hook[..., 2] > 195)).sum()
    cap = f[int(H * 0.40):int(H * 0.76), : int(W * 0.5)]
    dark = (cap.max(axis=-1) < 70).sum()  # caseta închisă a caption-ului
    cap_white = ((cap[..., 0] > 215) & (cap[..., 1] > 205) & (cap[..., 2] > 185)).sum()
    if white < 300 or cap_white < 60 or dark < 300:
        bad.append((i, int(white), int(cap_white), int(dark)))

print(f"{len(frames)} cadre, verificate de la {first}")
if bad:
    print("CLIPEȘTE în cadrele:", bad[:20])
    sys.exit(1)
print("Hook-ul și caption-ul sunt pe ecran în fiecare cadru.")
