from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from multivers_contracts.storage import repo_root

API_URL = "https://www.googleapis.com/youtube/v3"

SUFFIXES: tuple[str, ...] = ("sped up", "slowed", "reverb", "nightcore", "bass boosted", "8d", "karaoke")

# Căutarea adâncă: o piesă mare are sute de variante neoficiale, nu câteva zeci. YouTube dă cel mult 50 de rezultate
# pe pagină, iar o căutare costă 100 de unități din 10.000 pe zi: (titlu, sufix, pagini) dă 23 de căutări, ~2.300.
# Cu numele artistului în față găsim și ce n-are doar titlul (titluri generice, alte limbi); fără sufix și cu
# „lyrics” găsim reurcările originalului, care rămân în Radar, dar nu intră în Mina de aur.
DEEP_QUERIES: tuple[tuple[bool, str, int], ...] = (
    (False, "", 2), (False, "sped up", 2), (False, "slowed", 2), (False, "nightcore", 2),
    (False, "speed up", 1), (False, "slowed reverb", 1), (False, "reverb", 1), (False, "bass boosted", 1),
    (False, "8d", 1), (False, "karaoke", 1), (False, "instrumental", 1), (False, "acapella", 1),
    (False, "lyrics", 1), (False, "tiktok", 1),
    (True, "", 1), (True, "sped up", 1), (True, "slowed", 1), (True, "nightcore", 1), (True, "bass boosted", 1),
)
DEEP_MAX_RESULTS = 50

DAILY_QUOTA_UNITS = 10_000
COST = {"search": 100, "videos": 1, "channels": 1}
QUOTA_TZ = ZoneInfo("America/Los_Angeles")

SEARCH_TTL_SEC = 7 * 24 * 3600
STATS_TTL_SEC = 24 * 3600
MAX_RESULTS = 25
BATCH = 50
VIDEO_PARTS = "snippet,statistics,contentDetails"

DEFAULT_CACHE_PATH = Path("data/radar/youtube_cache.sqlite")

Fetch = Callable[[str, dict[str, str]], dict]


class QuotaExceeded(Exception):
    pass


class YouTubeError(Exception):
    pass


@dataclass
class Candidate:
    youtube_id: str
    url: str
    title: str
    description: str
    channel: str
    channel_id: str
    published_at: str
    views: int | None = None
    channel_subscribers: int | None = None
    duration_sec: float | None = None
    tags: list[str] = field(default_factory=list)
    category_id: str | None = None
    suffixes: list[str] = field(default_factory=list)


@dataclass
class SearchReport:
    candidates: list[Candidate]
    from_cache: list[str]
    from_api: list[str]
    skipped: list[str]

    @property
    def complete(self) -> bool:
        return not self.skipped


def build_query(title: str, suffix: str) -> str:
    return f"{' '.join(title.split())} {suffix}"


def quota_day(now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    return now.astimezone(QUOTA_TZ).date().isoformat()


def chunks(items: list[str], size: int = BATCH) -> Iterable[list[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def parse_search(response: dict) -> list[dict]:
    out = []
    for item in response.get("items", []):
        video_id = item.get("id", {}).get("videoId")
        if not video_id:
            continue
        snippet = item.get("snippet", {})
        out.append(
            {
                "youtube_id": video_id,
                "title": html.unescape(snippet.get("title", "")),
                "description": html.unescape(snippet.get("description", "")),
                "channel": html.unescape(snippet.get("channelTitle", "")),
                "channel_id": snippet.get("channelId", ""),
                "published_at": snippet.get("publishedAt", ""),
            }
        )
    return out


def to_int(raw: str | None) -> int | None:
    return int(raw) if raw is not None else None


def parse_duration(iso: str | None) -> float | None:
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?", iso or "")
    if not m or not iso or iso in ("P", "PT"):
        return None
    d, h, mi, sec = (float(x) if x else 0.0 for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + sec or None


def parse_videos(response: dict) -> dict[str, dict]:
    out = {}
    for item in response.get("items", []):
        snippet = item.get("snippet", {})
        out[item["id"]] = {
            "views": to_int(item.get("statistics", {}).get("viewCount")),
            "duration_sec": parse_duration(item.get("contentDetails", {}).get("duration")),
            "tags": snippet.get("tags", []),
            "category_id": snippet.get("categoryId"),
            "description": snippet.get("description", ""),
        }
    return out


def parse_channels(response: dict) -> dict[str, dict]:
    return {
        item["id"]: {"subscribers": to_int(item.get("statistics", {}).get("subscriberCount"))}
        for item in response.get("items", [])
    }


def merge(results: dict[str, list[dict]]) -> list[Candidate]:
    by_id: dict[str, Candidate] = {}
    for suffix, videos in results.items():
        for v in videos:
            c = by_id.get(v["youtube_id"])
            if c is None:
                c = Candidate(url=f"https://www.youtube.com/watch?v={v['youtube_id']}", **v)
                by_id[v["youtube_id"]] = c
            if suffix not in c.suffixes:
                c.suffixes.append(suffix)
    return list(by_id.values())


def http_fetch(endpoint: str, params: dict[str, str]) -> dict:
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise YouTubeError("Lipsește YOUTUBE_API_KEY. Pune cheia în .env (vezi .env.example).")
    url = f"{API_URL}/{endpoint}?{urllib.parse.urlencode({**params, 'key': key})}"
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        try:
            body = json.load(e)
        except ValueError:
            body = {}
        reasons = {err.get("reason") for err in body.get("error", {}).get("errors", [])}
        if reasons & {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"}:
            raise QuotaExceeded(
                "YouTube spune că s-a terminat cota de azi. Revino după ora 10:00 (ora României)."
            ) from e
        raise YouTubeError(f"YouTube a răspuns cu {e.code}: {body.get('error', {}).get('message', e.reason)}") from e


class Cache:
    def __init__(self, path: Path | str = DEFAULT_CACHE_PATH):
        path = Path(path)
        if str(path) != ":memory:":
            path = path if path.is_absolute() else repo_root() / path
            path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS responses (
                key TEXT PRIMARY KEY, body TEXT NOT NULL, fetched_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS quota (
                day TEXT PRIMARY KEY, units INTEGER NOT NULL);
            """
        )

    def get(self, key: str, ttl_sec: float, now: float) -> dict | None:
        row = self.db.execute("SELECT body, fetched_at FROM responses WHERE key = ?", (key,)).fetchone()
        if row is None or now - row[1] > ttl_sec:
            return None
        return json.loads(row[0])

    def put(self, key: str, body: dict, now: float) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO responses (key, body, fetched_at) VALUES (?, ?, ?)", (key, json.dumps(body), now)
        )
        self.db.commit()

    def used(self, day: str) -> int:
        row = self.db.execute("SELECT units FROM quota WHERE day = ?", (day,)).fetchone()
        return row[0] if row else 0

    def spend(self, day: str, units: int) -> None:
        self.db.execute(
            "INSERT INTO quota (day, units) VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET units = units + excluded.units",
            (day, units),
        )
        self.db.commit()


class Searcher:
    def __init__(
        self,
        cache: Cache | None = None,
        fetch: Fetch = http_fetch,
        daily_units: int = DAILY_QUOTA_UNITS,
        clock: Callable[[], float] = time.time,
    ):
        self.cache = cache or Cache()
        self.fetch = fetch
        self.daily_units = daily_units
        self.clock = clock

    def _day(self) -> str:
        return quota_day(datetime.fromtimestamp(self.clock(), UTC))

    def remaining_units(self) -> int:
        return max(0, self.daily_units - self.cache.used(self._day()))

    def remaining_searches(self) -> int:
        return self.remaining_units() // COST["search"]

    def _call(self, endpoint: str, params: dict[str, str]) -> dict:
        cost = COST[endpoint]
        if self.remaining_units() < cost:
            raise QuotaExceeded("S-a terminat cota YouTube de azi. Revino după ora 10:00 (ora României).")
        try:
            body = self.fetch(endpoint, params)
        except QuotaExceeded:
            self.cache.spend(self._day(), self.remaining_units())
            raise
        self.cache.spend(self._day(), cost)
        return body

    def search(self, title: str, suffix: str, refresh: bool = False) -> tuple[list[dict], bool]:
        query = build_query(title, suffix)
        key = f"search:{query.casefold()}"
        now = self.clock()
        if not refresh and (cached := self.cache.get(key, SEARCH_TTL_SEC, now)) is not None:
            return parse_search(cached), True
        body = self._call(
            "search",
            {"part": "snippet", "q": query, "type": "video", "maxResults": str(MAX_RESULTS), "order": "relevance"},
        )
        self.cache.put(key, body, now)
        return parse_search(body), False

    def search_page(self, query: str, page: int, refresh: bool = False) -> tuple[list[dict], bool, bool]:
        """O pagină de 50 de rezultate pentru `query`. Întoarce (videouri, din memorie, mai sunt pagini)."""
        query = " ".join(query.split())
        tokens: list[str | None] = [None]
        found: list[dict] = []
        cached_all, more = True, False
        for n in range(page):
            key = f"deep:{query.casefold()}:{n}"
            now = self.clock()
            body = None if refresh else self.cache.get(key, SEARCH_TTL_SEC, now)
            cached = body is not None
            if body is None:
                if n > 0 and not tokens[n]:
                    break
                params = {"part": "snippet", "q": query, "type": "video", "maxResults": str(DEEP_MAX_RESULTS), "order": "relevance"}
                if tokens[n]:
                    params["pageToken"] = tokens[n]
                body = self._call("search", params)
                self.cache.put(key, body, now)
            cached_all = cached_all and cached
            tokens.append(body.get("nextPageToken"))
            more = bool(body.get("nextPageToken"))
            if n == page - 1:
                found = parse_search(body)
        return found, cached_all, more

    def search_deep(self, title: str, artist: str = "", refresh: bool = False) -> SearchReport:
        """Ca search_track, dar cu DEEP_QUERIES: titlul și „artist titlu”, mai multe sufixe, câte 1-2 pagini de 50."""
        results: dict[str, list[dict]] = {}
        from_cache, from_api, skipped = [], [], []
        artist = " ".join((artist or "").split())
        for with_artist, suffix, pages in DEEP_QUERIES:
            if with_artist and not artist:
                continue
            base = f"{artist} {title}" if with_artist else title
            query = f"{base} {suffix}".strip()
            for page in range(1, pages + 1):
                label = f"{query} · p{page}"
                try:
                    videos, cached, more = self.search_page(query, page, refresh=refresh)
                except QuotaExceeded:
                    skipped.append(label)
                    break
                results.setdefault(suffix or ("artist" if with_artist else "titlu"), []).extend(videos)
                (from_cache if cached else from_api).append(label)
                if not more:
                    break
        report = SearchReport(merge(results), from_cache, from_api, skipped)
        self._add_stats(report.candidates)
        return report

    def _add_stats(self, candidates: list[Candidate]) -> None:
        if not candidates:
            return
        videos = self._lookup("videos", [c.youtube_id for c in candidates], VIDEO_PARTS, parse_videos)
        subs = self._lookup("channels", [c.channel_id for c in candidates if c.channel_id], "statistics", parse_channels)
        for c in candidates:
            v = videos.get(c.youtube_id, {})
            c.views = v.get("views")
            c.duration_sec = v.get("duration_sec")
            c.tags = v.get("tags", [])
            c.category_id = v.get("category_id")
            c.description = v.get("description") or c.description
            c.channel_subscribers = subs.get(c.channel_id, {}).get("subscribers")

    def _lookup(
        self, endpoint: str, ids: list[str], part: str, parse: Callable[[dict], dict[str, dict]]
    ) -> dict[str, dict]:
        now = self.clock()
        out: dict[str, dict] = {}
        missing = []
        for i in dict.fromkeys(ids):
            cached = self.cache.get(f"{endpoint}:{part}:{i}", STATS_TTL_SEC, now)
            if cached is None:
                missing.append(i)
            else:
                out[i] = cached
        for batch in chunks(missing):
            try:
                found = parse(self._call(endpoint, {"part": part, "id": ",".join(batch)}))
            except QuotaExceeded:
                break
            for i in batch:
                out[i] = found.get(i, {})
                self.cache.put(f"{endpoint}:{part}:{i}", out[i], now)
        return out

    def search_track(
        self, title: str, suffixes: Iterable[str] = SUFFIXES, with_stats: bool = True, refresh: bool = False
    ) -> SearchReport:
        results: dict[str, list[dict]] = {}
        from_cache, from_api, skipped = [], [], []
        for suffix in suffixes:
            try:
                videos, cached = self.search(title, suffix, refresh=refresh)
            except QuotaExceeded:
                skipped.append(suffix)
                continue
            results[suffix] = videos
            (from_cache if cached else from_api).append(suffix)

        candidates = merge(results)
        if with_stats and candidates:
            videos = self._lookup("videos", [c.youtube_id for c in candidates], VIDEO_PARTS, parse_videos)
            subs = self._lookup(
                "channels", [c.channel_id for c in candidates if c.channel_id], "statistics", parse_channels
            )
            for c in candidates:
                v = videos.get(c.youtube_id, {})
                c.views = v.get("views")
                c.duration_sec = v.get("duration_sec")
                c.tags = v.get("tags", [])
                c.category_id = v.get("category_id")
                c.description = v.get("description") or c.description
                c.channel_subscribers = subs.get(c.channel_id, {}).get("subscribers")
        return SearchReport(candidates, from_cache, from_api, skipped)


def search_track(title: str, cache_path: Path | str = DEFAULT_CACHE_PATH) -> SearchReport:
    return Searcher(Cache(cache_path)).search_track(title)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        sys.exit('Folosire: python -m multivers_radar.search "Noapte pe A2"')
    s = Searcher()
    report = s.search_track(" ".join(sys.argv[1:]))
    for c in sorted(report.candidates, key=lambda c: c.views or 0, reverse=True):
        print(f"{c.views or 0:>12,}  {c.title}  ·  {c.channel}  [{', '.join(c.suffixes)}]")
    print(
        f"\nDin memorie: {len(report.from_cache)} · cerute acum: {len(report.from_api)} · "
        f"sărite: {len(report.skipped)} · căutări rămase azi: {s.remaining_searches()}"
    )
