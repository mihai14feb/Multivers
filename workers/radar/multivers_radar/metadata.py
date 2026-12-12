from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from multivers_contracts import VariantType

NOISE = (
    r"sped[\s-]?up|speed[\s-]?up|slowed|reverb|nightcore|bass[\s-]?boost(?:ed)?|8d(?: audio)?|karaoke|acap+el+a"
    r"|instrumental|mash-?up|tiktok(?: version)?|\d+\s*(?:hour|h|ora|ore)|lyrics?|versuri|audio|official|oficial"
    r"|video|remix|version|edit|extended|loop"
)
SPEEDS: dict[str, tuple[float, float]] = {
    VariantType.sped_up: (1.08, 1.6),
    VariantType.slowed_reverb: (0.6, 0.95),
    VariantType.bass_boost: (0.97, 1.03),
    VariantType.karaoke: (0.97, 1.03),
    VariantType.acapella: (0.97, 1.03),
    VariantType.original: (0.97, 1.03),
}
MUSIC_CATEGORY = "10"
WEIGHTS = (0.55, 0.25, 0.2)
SAME_DURATION_SEC = 2.0


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", re.sub(NOISE, " ", plain(text)))


def coverage(needle: str, haystack: str) -> float:
    want = set(tokens(needle))
    return len(want & set(tokens(haystack))) / len(want) if want else 0.0


def text_score(title: str, description: str, song: str, artist: str) -> float:
    song_hit = max(coverage(song, title), 0.8 * coverage(song, description))
    artist_hit = max(coverage(artist, title), coverage(artist, description))
    return min(1.0, 0.8 * song_hit + 0.2 * artist_hit)


def speed(video_sec: float | None, track_sec: float | None) -> float | None:
    if not video_sec or not track_sec:
        return None
    return track_sec / video_sec


def duration_score(vtype: str, video_sec: float | None, track_sec: float | None) -> float:
    s = speed(video_sec, track_sec)
    if s is None or s < 0.5 or vtype not in SPEEDS:
        return 0.5
    low, high = SPEEDS[vtype]
    if low <= s <= high:
        return 1.0
    miss = low - s if s < low else s - high
    return max(0.0, 1 - miss / 0.15)


def signal_score(description: str, tags: Sequence[str], category_id: str | None, song: str, artist: str) -> float:
    link = bool(re.search(r"https?://\S*(?:youtu|spotify|apple\.co|music\.apple|deezer)", description))
    credit = coverage(artist, description) >= 0.99
    tagged = coverage(song, " ".join(tags)) >= 0.99
    music = category_id == MUSIC_CATEGORY
    return 0.35 * (link and credit) + 0.15 * credit + 0.3 * tagged + 0.2 * music


def estimate_pct(
    vtype: str,
    title: str,
    description: str,
    tags: Sequence[str],
    category_id: str | None,
    video_sec: float | None,
    song: str,
    artist: str,
    track_sec: float | None,
) -> float:
    parts = (
        text_score(title, description, song, artist),
        duration_score(vtype, video_sec, track_sec),
        signal_score(description, tags, category_id, song, artist),
    )
    if parts[0] == 0:
        return 0.0
    return round(100 * sum(w * p for w, p in zip(WEIGHTS, parts)), 1)


def similar_titles(a: str, b: str) -> bool:
    ta, tb = set(tokens(a)), set(tokens(b))
    return bool(ta | tb) and len(ta & tb) / len(ta | tb) >= 0.8


def reupload_groups(items: Sequence[tuple[str, str, str, float | None]]) -> list[list[str]]:
    groups: list[tuple[str, str, float | None, list[str]]] = []
    for vid, vtype, title, sec in items:
        for g_type, g_title, g_sec, members in groups:
            same_len = sec is None or g_sec is None or abs(sec - g_sec) <= SAME_DURATION_SEC
            if g_type == vtype and same_len and similar_titles(title, g_title):
                members.append(vid)
                break
        else:
            groups.append((vtype, title, sec, [vid]))
    return [g[3] for g in groups]
