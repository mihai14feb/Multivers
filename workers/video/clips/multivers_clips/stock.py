"""Rezerva de filmări: când clipul nu are filmarea artistului, caută una gratuită pe Pixabay.

Pixabay (https://pixabay.com/api/docs/) cere:
- cheia în fiecare cerere (`key=`), citită din PIXABAY_API_KEY;
- căutările păstrate 24 de ore, fără descărcări în masă;
- filmările descărcate pe serverul nostru, nu legate direct;
- sursa arătată: autorul și pagina filmării ajung în fișa clipului.

Tot ce se descarcă rămâne în `cache_dir`. Fără internet sau fără cheie se folosește o filmare de acolo,
așa că după prima rulare cu net rezerva merge și offline.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

API_URL = "https://pixabay.com/api/videos/"
PROVIDER = "pixabay"
KEY_ENV = "PIXABAY_API_KEY"
CACHE_HOURS = 24
MAX_BYTES = 60_000_000  # o filmare mai mare nu merită pe Wi-Fi-ul de la eveniment
MIN_CROP_HEIGHT = 1080  # după tăierea la 9:16, cel puțin atâtea linii, ca să nu se vadă pixelii
TIMEOUT_SEC = 20

# Ce căutăm pentru fiecare variantă: starea ei, în imagini fără oameni în prim-plan.
QUERIES: dict[str, str] = {
    "slowed_reverb": "night city rain",
    "sped_up": "neon city night",
    "bass_boost": "concert lights",
    "acapella": "studio microphone",
    "karaoke": "neon lights",
    "mashup": "party lights",
}
DEFAULT_QUERY = "city lights night"
PICK_FROM = 3  # dintre primele atâtea filmări se alege; tot atâtea se descarcă dinainte, pe variantă
FILE_PREFIX = "pixabay_"

FetchJson = Callable[[str], dict]
FetchFile = Callable[[str, Path], None]


class StockError(Exception):
    """Căutarea sau descărcarea nu a mers. Mesajul nu conține cheia."""


@dataclass(frozen=True)
class StockClip:
    path: Path
    provider: str
    author: str
    url: str  # pagina filmării pe Pixabay
    file_name: str


def query_for(variant_type: str) -> str:
    return QUERIES.get(str(variant_type), DEFAULT_QUERY)


def _scrub(text: str, key: str | None) -> str:
    return text.replace(key, "***") if key else text


def _http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Multivers/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:  # noqa: S310 (adresă fixă, https)
        return json.load(resp)


def _http_file(url: str, dst: Path) -> None:
    part = dst.with_suffix(dst.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Multivers/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp, part.open("wb") as out:  # noqa: S310
        while chunk := resp.read(1 << 20):
            out.write(chunk)
    part.replace(dst)


def pick_rendition(videos: dict) -> dict | None:
    """Cea mai mică variantă a filmării care, tăiată la 9:16, are destule linii. Altfel cea mai mare sub limită."""
    usable = []
    for name in ("tiny", "small", "medium", "large"):
        r = videos.get(name) or {}
        if not r.get("url") or not r.get("width") or not r.get("height"):
            continue
        if r.get("size", 0) > MAX_BYTES:
            continue
        crop_h = min(r["height"], r["width"] * 16 / 9)  # câte linii rămân în cadrul vertical
        usable.append((crop_h, r.get("size", 0), name, r))
    if not usable:
        return None
    good = [u for u in usable if u[0] >= MIN_CROP_HEIGHT]
    chosen = min(good, key=lambda u: u[1]) if good else max(usable, key=lambda u: u[0])
    return {**chosen[3], "name": chosen[2]}


def rank_hits(hits: list[dict], min_sec: float) -> list[dict]:
    """Filmările destul de lungi, cu o variantă bună, cele verticale primele."""
    ranked = []
    for hit in hits:
        rendition = pick_rendition(hit.get("videos") or {})
        if rendition is None or (hit.get("duration") or 0) < min_sec:
            continue
        portrait = rendition["height"] > rendition["width"]
        ranked.append((not portrait, -rendition["height"], hit.get("id", 0), {**hit, "_rendition": rendition}))
    return [r[3] for r in sorted(ranked, key=lambda r: r[:3])]


class Stock:
    """Căutare și descărcare pe Pixabay, cu tot ce s-a descărcat păstrat în `cache_dir`."""

    def __init__(self, cache_dir: Path, key: str | None = None,
                 fetch_json: FetchJson = _http_json, fetch_file: FetchFile = _http_file,
                 clock: Callable[[], float] = time.time):
        self.dir = Path(cache_dir)
        self.key = key if key is not None else (os.environ.get(KEY_ENV) or "").strip() or None
        self.fetch_json, self.fetch_file, self.clock = fetch_json, fetch_file, clock

    # ----------------------------------------------------------------- căutarea, păstrată 24 de ore
    def search(self, query: str) -> list[dict]:
        cache = self.dir / "cautari" / (hashlib.sha1(query.encode()).hexdigest()[:16] + ".json")
        if cache.is_file():
            saved = json.loads(cache.read_text(encoding="utf-8"))
            if self.clock() - saved.get("at", 0) < CACHE_HOURS * 3600:
                return saved["hits"]
        if not self.key:
            raise StockError(f"Lipsește {KEY_ENV} în .env.")
        params = urllib.parse.urlencode({"key": self.key, "q": query, "video_type": "film",
                                         "safesearch": "true", "per_page": 30, "order": "popular"})
        try:
            data = self.fetch_json(f"{API_URL}?{params}")
        except urllib.error.HTTPError as err:
            hint = " Verifică PIXABAY_API_KEY." if err.code in (400, 401, 403) else ""
            raise StockError(f"Pixabay a răspuns {err.code}.{hint}") from None
        except Exception as err:  # fără net, DNS, timeout
            raise StockError(_scrub(f"Pixabay nu răspunde ({err.__class__.__name__}).", self.key)) from None
        hits = data.get("hits") or []
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"at": self.clock(), "query": query, "hits": hits}), encoding="utf-8")
        return hits

    # ----------------------------------------------------------------- filmările descărcate
    def _sidecar(self, video: Path) -> Path:
        return video.with_suffix(".json")

    def cached(self, query: str | None = None) -> list[StockClip]:
        """Filmările descărcate deja; cu `query`, doar cele aduse pentru căutarea aceea."""
        out = []
        for meta in sorted((self.dir / "filmari").glob("*.json")) if (self.dir / "filmari").is_dir() else []:
            video = meta.with_suffix(".mp4")
            if video.is_file() and video.stat().st_size > 0:
                info = json.loads(meta.read_text(encoding="utf-8"))
                if query is None or info.get("query") == query:
                    out.append(StockClip(path=video, provider=info["provider"], author=info["author"],
                                         url=info["url"], file_name=video.name))
        return out

    def _video_path(self, hit: dict) -> Path:
        return self.dir / "filmari" / f"{FILE_PREFIX}{hit['id']}_{hit['_rendition']['name']}.mp4"

    def is_cached(self, hit: dict) -> bool:
        video = self._video_path(hit)
        return video.is_file() and video.stat().st_size > 0

    def download(self, hit: dict) -> StockClip:
        rendition = hit["_rendition"]
        video = self._video_path(hit)
        video.parent.mkdir(parents=True, exist_ok=True)
        author = hit.get("user") or "Pixabay"
        clip = StockClip(path=video, provider=PROVIDER, author=author,
                         url=hit.get("pageURL") or f"https://pixabay.com/videos/id-{hit['id']}/", file_name=video.name)
        if not video.is_file() or video.stat().st_size == 0:
            try:
                self.fetch_file(rendition["url"], video)
            except Exception as err:
                raise StockError(_scrub(f"Descărcarea filmării {hit['id']} nu a mers ({err.__class__.__name__}).",
                                        self.key)) from None
        meta = {k: v for k, v in asdict(clip).items() if k != "path"}
        self._sidecar(video).write_text(json.dumps({**meta, "query": hit.get("_query")}, ensure_ascii=False),
                                        encoding="utf-8")
        return clip

    # ----------------------------------------------------------------- ce folosește worker-ul
    def candidates(self, variant_type: str, min_sec: float = 10.0, count: int = PICK_FROM) -> list[dict]:
        """Filmările propuse pentru o variantă, fără să descarce nimic. Pentru un ecran de alegere.

        Fiecare are `source_file`: numele cu care worker-ul o folosește dacă ajunge în `clip.source_file`.
        """
        query = query_for(variant_type)
        out = []
        for hit in rank_hits(self.search(query), min_sec)[:count]:
            r = hit["_rendition"]
            out.append({"id": hit["id"], "author": hit.get("user") or "Pixabay", "url": hit.get("pageURL"),
                        "duration": hit.get("duration"), "thumbnail": r.get("thumbnail"),
                        "source_file": self._video_path(hit).name, "cached": self.is_cached(hit)})
        return out

    def by_source_file(self, source_file: str | None) -> StockClip | None:
        """Filmarea aleasă de om (`clip.source_file` = „pixabay_<id>_….mp4”): din ce e descărcat sau de pe Pixabay."""
        match = re.match(rf"^{FILE_PREFIX}(\d+)_", source_file or "")
        if not match:
            return None
        pixabay_id = match.group(1)
        local = [c for c in self.cached() if c.file_name.startswith(f"{FILE_PREFIX}{pixabay_id}_")]
        if local:
            return local[0]
        if not self.key:
            return None
        params = urllib.parse.urlencode({"key": self.key, "id": pixabay_id})
        try:
            hits = self.fetch_json(f"{API_URL}?{params}").get("hits") or []
        except Exception:
            return None
        ranked = rank_hits(hits, 0)
        if not ranked:
            return None
        try:
            return self.download({**ranked[0], "_query": None})
        except StockError:
            return None

    def find(self, variant_type: str, seed: str, min_sec: float) -> tuple[StockClip | None, str | None]:
        """O filmare pentru clip, sau None. Al doilea rezultat spune, în română, de ce s-a ales rezerva locală.

        `seed` (id-ul clipului) alege mereu aceeași filmare pentru același clip și filmări diferite pentru clipuri
        diferite ale aceleiași piese. Dacă filmarea aleasă nu e descărcată, dar alta dintre cele propuse este,
        se folosește aceea: la demo nu se așteaptă după Wi-Fi.
        """
        index = int(hashlib.sha1(seed.encode()).hexdigest(), 16)
        query = query_for(variant_type)
        note = None
        try:
            hits = rank_hits(self.search(query), min_sec)
            if hits:
                top = [{**h, "_query": query} for h in hits[:PICK_FROM]]
                chosen = top[index % len(top)]
                ready = [h for h in top if self.is_cached(h)]
                if not self.is_cached(chosen) and ready:
                    chosen = ready[index % len(ready)]
                try:
                    return self.download(chosen), None
                except StockError as err:
                    note = str(err)
            else:
                note = f"Pixabay nu are filmări potrivite pentru „{query}”."
        except StockError as err:
            note = str(err)
        local = self.cached(query) or self.cached()
        if local:
            return local[index % len(local)], note
        return None, note

    def prefetch(self, per_variant: int = PICK_FROM, min_sec: float = 10.0,
                 on_step: Callable[[str], None] = lambda _m: None) -> dict[str, int]:
        """Descarcă dinainte filmările propuse pentru fiecare variantă. Întoarce câte sunt gata pe variantă."""
        ready: dict[str, int] = {}
        for variant_type, query in QUERIES.items():
            try:
                hits = rank_hits(self.search(query), min_sec)[:per_variant]
            except StockError as err:
                on_step(f"{variant_type}: {err}")
                ready[variant_type] = len(self.cached(query))
                continue
            done = 0
            for hit in hits:
                try:
                    self.download({**hit, "_query": query})
                    done += 1
                except StockError as err:
                    on_step(f"{variant_type}: {err}")
            ready[variant_type] = done
            on_step(f"{variant_type} („{query}”): {done} filmări gata")
        return ready
