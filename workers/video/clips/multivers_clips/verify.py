"""Verificarea fișierului exportat: se uită la clipul randat, nu la ce am cerut să se randeze.

Rezultatul are trei stări:
- READY: fișierul respectă profilul și se poate publica (de un om; nimic nu se publică automat);
- REVIEW: se poate reda, dar ceva trebuie văzut de un om (durată neobișnuită, fără faststart, cadre negre...);
- FAILED: fișierul nu e bun de publicat (nu se citește, altă mărime, alt codec, fără sunet, erori la decodare).

Profilul Instagram Reels urmează pagina de ajutor Instagram „Reels Resolution and Size”: 9:16, cel puțin 30 de
cadre pe secundă, H.264 High progresiv, 4:2:0, sunet AAC stereo la 48 kHz. Lungimile sunt ale noastre: sub 3 s nu
se publică ca Reel; peste 90 s cerem o privire de om.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

READY, REVIEW, FAILED = "READY", "REVIEW", "FAILED"


@dataclass(frozen=True)
class Profile:
    name: str
    width: int = 1080
    height: int = 1920
    fps: float = 30.0
    fps_range: tuple[float, float] = (23.0, 60.0)
    video_codec: str = "h264"
    pix_fmt: str = "yuv420p"
    audio_codec: str = "aac"
    audio_rates: tuple[int, ...] = (48000,)
    audio_channels: int = 2
    min_sec: float = 3.0
    review_above_sec: float = 90.0
    max_sec: float = 900.0
    max_kbps: float = 25000.0
    need_audio: bool = True


INSTAGRAM_REELS = Profile("instagram_reels")
# clipurile Multivers ies din Remotion; același profil, dar acceptă și 44,1 kHz
MULTIVERS_CLIP = Profile("multivers_clip", audio_rates=(48000, 44100))


@dataclass
class Check:
    name: str
    ok: bool
    level: str            # ce stare dă dacă pică: REVIEW sau FAILED
    value: object = None
    expected: object = None


@dataclass
class Verification:
    status: str
    profile: str
    checks: list[Check] = field(default_factory=list)

    @property
    def problems(self) -> list[Check]:
        return [c for c in self.checks if not c.ok]

    def to_dict(self) -> dict:
        return {"status": self.status, "profile": self.profile, "checks": [asdict(c) for c in self.checks]}


def _probe(path: Path) -> dict | None:
    done = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                          capture_output=True, text=True)
    if done.returncode != 0:
        return None
    try:
        return json.loads(done.stdout)
    except ValueError:
        return None


def _rate(text: str) -> float:
    try:
        num, _, den = text.partition("/")
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def moov_first(path: Path) -> bool:
    """Indexul fișierului (moov) e înaintea datelor (mdat): clipul pornește fără să fie descărcat tot."""
    with path.open("rb") as handle:
        offset, size = 0, path.stat().st_size
        while offset + 8 <= size:
            handle.seek(offset)
            header = handle.read(16)
            length, kind = int.from_bytes(header[:4], "big"), header[4:8]
            if length == 1:
                length = int.from_bytes(header[8:16], "big")
            if kind == b"moov":
                return True
            if kind == b"mdat" or length < 8:
                return False
            offset += length
    return False


def decode_errors(path: Path) -> str:
    """Decodează tot fișierul și întoarce erorile (șir gol dacă nu sunt)."""
    done = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-i", str(path), "-f", "null", "-"],
                          capture_output=True, text=True)
    return done.stderr.strip()[-300:] if (done.returncode != 0 or done.stderr.strip()) else ""


def black_seconds(path: Path) -> float:
    """Câte secunde din clip sunt cadre negre."""
    done = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf", "blackdetect=d=0.5:pix_th=0.08", "-an",
                           "-f", "null", "-"], capture_output=True, text=True)
    return sum(float(v) for v in re.findall(r"black_duration:([0-9.]+)", done.stderr))


def verify_export(path: str | Path, expected_sec: float | None = None, profile: Profile = INSTAGRAM_REELS) -> Verification:
    """Verifică fișierul de pe disc față de profil și față de durata din plan."""
    path = Path(path)
    checks: list[Check] = []

    def add(name: str, ok: bool, level: str, value: object = None, expected: object = None) -> bool:
        checks.append(Check(name, bool(ok), level, value, expected))
        return bool(ok)

    def done() -> Verification:
        failed = [c for c in checks if not c.ok]
        status = FAILED if any(c.level == FAILED for c in failed) else REVIEW if failed else READY
        return Verification(status, profile.name, checks)

    info = _probe(path) if path.is_file() and path.stat().st_size > 0 else None
    if not add("readable", info is not None, FAILED, path.name):
        return done()
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not add("video_stream", video is not None, FAILED):
        return done()

    add("video_codec", video.get("codec_name") == profile.video_codec, FAILED, video.get("codec_name"), profile.video_codec)
    add("h264_high", video.get("profile") == "High", REVIEW, video.get("profile"), "High")
    size = (video.get("width"), video.get("height"))
    add("size", size == (profile.width, profile.height), FAILED, list(size), [profile.width, profile.height])
    sar = video.get("sample_aspect_ratio", "1:1")
    add("square_pixels", sar in ("1:1", "0:1", "N/A"), FAILED, sar, "1:1")
    rotation = next((d.get("rotation") for d in video.get("side_data_list", []) if "rotation" in d), 0)
    add("no_rotation", not rotation, FAILED, rotation, 0)
    pix_fmt, color_range = video.get("pix_fmt"), video.get("color_range")
    # yuvj420p e tot 4:2:0, dar cu interval întreg („full range”): se redă, însă unele platforme îl arată spălăcit
    add("chroma_420", pix_fmt in (profile.pix_fmt, "yuvj420p"), FAILED, pix_fmt, profile.pix_fmt)
    add("limited_range", pix_fmt == profile.pix_fmt and color_range in (None, "tv", "unknown"), REVIEW,
        f"{pix_fmt}/{color_range}", f"{profile.pix_fmt}/tv")
    add("progressive", video.get("field_order", "progressive") in ("progressive", "unknown"), FAILED, video.get("field_order"))
    fps = _rate(video.get("avg_frame_rate", "0/1"))
    if add("fps_in_range", profile.fps_range[0] <= fps <= profile.fps_range[1], FAILED, round(fps, 3), list(profile.fps_range)):
        add("fps", abs(fps - profile.fps) < 0.01, REVIEW, round(fps, 3), profile.fps)
        add("constant_fps", abs(fps - _rate(video.get("r_frame_rate", "0/1"))) < 0.01, REVIEW, video.get("r_frame_rate"))

    if audio is None:
        add("audio_stream", not profile.need_audio, FAILED, None, "aac")
    else:
        add("audio_codec", audio.get("codec_name") == profile.audio_codec, FAILED, audio.get("codec_name"), profile.audio_codec)
        rate = int(audio.get("sample_rate", 0) or 0)
        add("audio_rate", rate in profile.audio_rates, REVIEW, rate, list(profile.audio_rates))
        add("audio_channels", audio.get("channels") == profile.audio_channels, REVIEW, audio.get("channels"), profile.audio_channels)

    duration = float(info.get("format", {}).get("duration", 0) or 0)
    video_sec = float(video.get("duration", duration) or duration)
    add("duration_min", duration >= profile.min_sec, FAILED, round(duration, 3), profile.min_sec)
    add("duration_max", duration <= profile.max_sec, FAILED, round(duration, 3), profile.max_sec)
    add("duration_usual", duration <= profile.review_above_sec, REVIEW, round(duration, 3), profile.review_above_sec)
    if expected_sec is not None:
        gap = abs(video_sec - expected_sec)
        if add("duration_as_planned", gap <= 0.5, FAILED, round(video_sec, 3), round(expected_sec, 3)):
            add("duration_exact", gap <= 0.1, REVIEW, round(video_sec, 3), round(expected_sec, 3))
    if audio is not None and audio.get("duration"):
        add("audio_video_same_length", abs(float(audio["duration"]) - video_sec) <= 0.1, REVIEW,
            round(float(audio["duration"]) - video_sec, 3), 0)
    kbps = float(info.get("format", {}).get("bit_rate", 0) or 0) / 1000
    add("bitrate", 0 < kbps <= profile.max_kbps, REVIEW, round(kbps), profile.max_kbps)
    add("faststart", moov_first(path), REVIEW)
    errors = decode_errors(path)
    add("decodes_clean", not errors, FAILED, errors or None)
    black = black_seconds(path)
    add("not_black", black <= 0.5 * max(duration, 0.001), REVIEW, round(black, 2))
    return done()
