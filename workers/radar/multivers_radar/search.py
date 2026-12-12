"""Căutări YouTube pentru variantele neoficiale ale unei piese.

Pentru fiecare piesă caută „<titlu> <sufix>” cu fiecare sufix din SUFFIXES, apoi
cere vizualizările și abonații canalelor. Totul se memorează local (SQLite), ca să
nu consumăm cota YouTube de două ori pe aceeași întrebare.

Cota YouTube Data API: 10.000 de unități pe zi, resetată la miezul nopții, ora
Pacificului. O căutare (search.list) costă 100 de unități, deci ~100 de căutări pe zi.
videos.list și channels.list costă 1 unitate pentru până la 50 de id-uri.

Modulul nu decide tipul variantei și nici potrivirea: asta fac classify.py și match.py.
"""

from __future__ import annotations

import html
import json
import os
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

API_URL = "https://www.googleapis.com/youtube/v3"

SUFFIXES: tuple[str, ...] = ("sped up", "slowed", "reverb", "nightcore", "bass boosted", "8d", "karaoke")

DAILY_QUOTA_UNITS = 10_000
COST = {"search": 100, "videos": 1, "channels": 1}
QUOTA_TZ = ZoneInfo("America/Los_Angeles")

SEARCH_TTL_SEC = 7 * 24 * 3600  # rezultatele unei căutări se schimbă încet
STATS_TTL_SEC = 24 * 3600  # vizualizările le vrem proaspete, dar sunt ieftine
MAX_RESULTS = 25  # pe căutare; costul e același, 100 de unități, oricât ai cere (max 50)
BATCH = 50  # id-uri pe un apel videos.list / channels.list

DEFAULT_CACHE_PATH = Path("data/radar/youtube_cache.sqlite")

Fetch = Callable[[str, dict[str, str]], dict]


class QuotaExceeded(Exception):
    """Nu mai avem cotă YouTube azi."""


class YouTubeError(Exception):
    """YouTube a răspuns cu o eroare."""


@dataclass
class Candidate:
    """Un video găsit la căutare, înainte de amprentă și clasificare."""

    youtube_id: str
    url: str
    title: str
    description: str
    channel: str
    channel_id: str
    published_at: str
    views: int | None = None
    channel_subscribers: int | None = None
    suffixes: list[str] = field(default_factory=list)


@dataclass
class SearchReport:
    candidates: list[Candidate]
    from_cache: list[str]  # sufixele luate din memorie
    from_api: list[str]  # sufixele pentru care am chemat YouTube
    skipped: list[str]  # sufixele sărite pentru că s-a terminat cota

    @property
    def complete(self) -> bool:
        return not self.skipped


# --------------------------------------------------------------------------- funcții mici, testabile


def build_query(title: str, suffix: str) -> str:
    return f"{' '.join(title.split())} {suffix}"


def quota_day(now: datetime | None = None) -> str:
    """Ziua de cotă YouTube (ora Pacificului), ca „2026-12-12”."""
    now = now or datetime.now(timezone.utc)
    return now.astimezone(QUOTA_TZ).date().isoformat()


def chunks(items: list[str], size: int = BATCH) -> Iterable[list[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def parse_search(response: dict) -> list[dict]:
    """Extrage videourile dintr-un răspuns search.list. Titlurile vin cu entități HTML."""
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


def parse_counts(response: dict, key: str) -> dict[str, int | None]:
    """Din videos.list (viewCount) sau channels.list (subscriberCount): id → număr."""
    out: dict[str, int | None] = {}
    for item in response.get("items", []):
        raw = item.get("statistics", {}).get(key)
        out[item["id"]] = int(raw) if raw is not None else None
    return out


def merge(results: dict[str, list[dict]]) -> list[Candidate]:
    """Unește rezultatele pe sufixe; un video găsit de mai multe căutări apare o dată."""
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


# --------------------------------------------------------------------------- HTTP


def http_fetch(endpoint: str, params: dict[str, str]) -> dict:
    """GET la YouTube Data API. Cheia vine din YOUTUBE_API_KEY."""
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
            raise QuotaExceeded("YouTube spune că s-a terminat cota de azi. Revino după ora 10:00 (ora României).") from e
        raise YouTubeError(f"YouTube a răspuns cu {e.code}: {body.get('error', {}).get('message', e.reason)}") from e


# --------------------------------------------------------------------------- memoria locală


class Cache:
    """Răspunsurile YouTube și unitățile consumate, într-un fișier SQLite din data/."""

    def __init__(self, path: Path | str = DEFAULT_CACHE_PATH):
        path = Path(path)
        if str(path) != ":memory:":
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


# --------------------------------------------------------------------------- căutarea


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
        return quota_day(datetime.fromtimestamp(self.clock(), timezone.utc))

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
            # YouTube știe mai bine: marcăm ziua ca plină, ca să nu mai încercăm.
            self.cache.spend(self._day(), self.remaining_units())
            raise
        self.cache.spend(self._day(), cost)
        return body

    def search(self, title: str, suffix: str, refresh: bool = False) -> tuple[list[dict], bool]:
        """O căutare. Întoarce (videourile, dacă au venit din memorie)."""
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

    def _counts(self, endpoint: str, ids: list[str], stat: str) -> dict[str, int | None]:
        """Vizualizări sau abonați, cu memorie pe fiecare id."""
        now = self.clock()
        out: dict[str, int | None] = {}
        missing = []
        for i in dict.fromkeys(ids):
            cached = self.cache.get(f"{endpoint}:{i}", STATS_TTL_SEC, now)
            if cached is None:
                missing.append(i)
            else:
                out[i] = cached["count"]
        for batch in chunks(missing):
            try:
                counts = parse_counts(self._call(endpoint, {"part": "statistics", "id": ",".join(batch)}), stat)
            except QuotaExceeded:
                break  # rămân necunoscute; căutările făcute nu se pierd
            for i in batch:
                out[i] = counts.get(i)
                self.cache.put(f"{endpoint}:{i}", {"count": counts.get(i)}, now)
        return out

    def search_track(
        self, title: str, suffixes: Iterable[str] = SUFFIXES, with_stats: bool = True, refresh: bool = False
    ) -> SearchReport:
        """Toate căutările pentru o piesă. Ce e în memorie nu costă nimic; ce nu încape în cotă se sare."""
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
            views = self._counts("videos", [c.youtube_id for c in candidates], "viewCount")
            subs = self._counts("channels", [c.channel_id for c in candidates if c.channel_id], "subscriberCount")
            for c in candidates:
                c.views = views.get(c.youtube_id)
                c.channel_subscribers = subs.get(c.channel_id)
        return SearchReport(candidates, from_cache, from_api, skipped)


def search_track(title: str, cache_path: Path | str = DEFAULT_CACHE_PATH) -> SearchReport:
    """Scurtătură: caută o piesă cu toate sufixele, cu memoria din data/radar."""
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
