"""Tăierea cu ffmpeg: audio-ul pe secvența aleasă, clipul la 9:16 și miniatura."""

import subprocess
from pathlib import Path

WIDTH, HEIGHT, FPS = 1080, 1920, 30


def crop_filter(src_w: int, src_h: int, out_w: int = WIDTH, out_h: int = HEIGHT, center_x: float = 0.5) -> str:
    """Filtrul ffmpeg care umple cadrul 9:16 și taie ce rămâne pe dinafară.

    `center_x` (0 = stânga, 1 = dreapta) spune unde e artistul; cadrul se oprește la marginile filmării.
    """
    if src_w <= 0 or src_h <= 0:
        raise ValueError("Clipul nu are dimensiuni valide.")
    scale = max(out_w / src_w, out_h / src_h)
    w = max(out_w, 2 * round(src_w * scale / 2))
    h = max(out_h, 2 * round(src_h * scale / 2))
    x = round(min(max(center_x * w - out_w / 2, 0), w - out_w))
    return f"scale={w}:{h},crop={out_w}:{out_h}:{x}:{(h - out_h) // 2}"


def _run(args: list[str]) -> None:
    done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"ffmpeg a eșuat: {done.stderr.strip()[-400:]}")


def probe_size(path: str | Path) -> tuple[int, int]:
    """Lățimea și înălțimea, așa cum se văd pe ecran (ține cont de rotirea filmărilor de pe telefon)."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:stream_side_data=rotation", "-of", "default=nw=1:nk=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    values = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    w, h = int(values["width"]), int(values["height"])
    if abs(int(float(values.get("rotation", 0)))) in (90, 270):
        w, h = h, w
    return w, h


def probe_duration(path: str | Path) -> float:
    """Durata unui fișier audio sau video, în secunde."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def cut_audio(src: str | Path, dst: str | Path, start_sec: float, duration_sec: float, fade_sec: float = 0.4) -> None:
    """Secvența aleasă, ca WAV stereo. Fără fade la început (primul beat rămâne întreg), fade scurt la final."""
    fade_at = max(0.0, duration_sec - fade_sec)
    _run(["-ss", f"{start_sec:.3f}", "-t", f"{duration_sec:.3f}", "-i", str(src),
          "-af", f"afade=t=out:st={fade_at:.3f}:d={fade_sec:.3f}", "-ac", "2", "-ar", "48000", str(dst)])


def cut_video(src: str | Path, dst: str | Path, duration_sec: float, start_sec: float = 0.0,
              follow_subject: bool = True) -> float:
    """Clipul artistului la 1080 × 1920, 30 fps, fără sunet. Dacă e mai scurt decât secvența, se reia.

    Cu `follow_subject`, cadrul vertical se pune pe artist (multivers_clips.framing), altfel la mijloc.
    Întoarce centrul ales (0 = stânga, 1 = dreapta).
    """
    from .framing import subject_center

    w, h = probe_size(src)
    center = subject_center(src, WIDTH, HEIGHT, start_sec, duration_sec) if follow_subject else 0.5
    _run(["-stream_loop", "-1", "-ss", f"{start_sec:.3f}", "-i", str(src), "-t", f"{duration_sec:.3f}",
          "-vf", f"{crop_filter(w, h, center_x=center)},fps={FPS}", "-an", "-c:v", "libx264", "-preset", "veryfast",
          "-crf", "18", "-pix_fmt", "yuv420p", str(dst)])
    return center


def thumbnail(src: str | Path, dst: str | Path, at_sec: float = 1.0, width: int = 540) -> None:
    """Un cadru JPEG din clipul randat."""
    _run(["-ss", f"{at_sec:.3f}", "-i", str(src), "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(dst)])
