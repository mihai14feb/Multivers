from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field

from .audio import AUDIO_MIN_PCT, AUDIO_OTHER_PCT
from .metadata import coverage, plain

AI = re.compile(r"\b(ai|a\.i\.|inteligenta artificiala|suno|udio|rvc|so-?vits|voice ?model|model de voce|deepfake|generat[a]?)\b")
NEW = re.compile(r"\b(nelansat[a]?|unreleased|leak(ed)?|piesa noua|new song|snippet|inedit[a]?)\b")
SEARCHES = ("ai", "ai cover", "piesa noua")
SHOW = {"ai": "AI", "a.i.": "AI", "rvc": "RVC", "suno": "Suno", "udio": "Udio", "generata": "generată", "inteligenta artificiala": "inteligență artificială"}
CLONE_PCT = 70
SUSPECT_PCT = 40


@dataclass
class Clone:
    youtube_id: str
    url: str
    title: str
    channel: str
    views: int
    score: int
    verdict: str
    reasons: list[str] = field(default_factory=list)
    catalog_track_id: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", plain(text))


def own_channel(channel: str, artist: str) -> bool:
    c, a = compact(channel), compact(artist)
    return bool(a) and c in (a, f"{a}topic", f"{a}vevo", f"{a}official")


def catalog_match(title: str, catalog: Sequence[dict]) -> dict | None:
    return next((t for t in catalog if coverage(t["title"], title) >= 0.8), None)


def assess(video: dict, artist: str, catalog: Sequence[dict], audio_pct: float | None = None) -> Clone | None:
    title, desc = video.get("title", ""), video.get("description", "")
    text = plain(" ".join([title, desc, *video.get("tags", [])]))
    if coverage(artist, f"{title} {desc} {video.get('channel', '')}") < 1 or own_channel(video.get("channel", ""), artist):
        return None
    if audio_pct is not None and audio_pct >= AUDIO_MIN_PCT:
        return None
    known = catalog_match(title, catalog)
    score, reasons = 0, []
    if marks := list(dict.fromkeys(SHOW.get(m.group(0), m.group(0)) for m in AI.finditer(text))):
        score += 50
        reasons.append(f"Se declară făcut cu AI ({', '.join(marks)})")
    if known:
        reasons.append(f"Folosește titlul piesei „{known['title']}”, dar nu e înregistrarea ei")
    else:
        score += 25
        reasons.append("Nu e în catalogul semnat al artistului")
    if NEW.search(text):
        score += 15
        reasons.append("Se prezintă drept piesă nouă sau nelansată")
    if audio_pct is not None and audio_pct < AUDIO_OTHER_PCT:
        score += 20
        reasons.append("Sunetul nu seamănă cu nicio înregistrare din catalog")
    score += 10
    reasons.append("Canal neoficial")
    score = min(100, score)
    if score < SUSPECT_PCT:
        return None
    return Clone(video["youtube_id"], video.get("url") or f"https://www.youtube.com/watch?v={video['youtube_id']}", title,
                 video.get("channel", ""), int(video.get("views") or 0), score, "clona" if score >= CLONE_PCT else "suspect",
                 reasons, known and known["id"])


def scan(videos: Sequence[dict], artist: str, catalog: Sequence[dict], audio: dict[str, float] | None = None) -> list[Clone]:
    audio = audio or {}
    found = (assess(v, artist, catalog, audio.get(v["youtube_id"])) for v in videos)
    return sorted((c for c in found if c), key=lambda c: (-c.score, -c.views))
