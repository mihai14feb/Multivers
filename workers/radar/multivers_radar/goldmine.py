from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta

from multivers_contracts import (
    DemandBar,
    GoldmineItem,
    ProcessStatus,
    RadarStatus,
    RadarVideo,
    Track,
    Variant,
    VariantType,
)


def counted(videos: list[RadarVideo]) -> list[RadarVideo]:
    return [v for v in videos if v.status != RadarStatus.ignored]


def demand(videos: list[RadarVideo]) -> list[DemandBar]:
    views: dict[str, int] = defaultdict(int)
    for v in videos:
        views[v.variant_type] += v.views
    return [DemandBar(variant_type=k, views=n) for k, n in sorted(views.items(), key=lambda kv: kv[1], reverse=True)]


def official_count(variants: list[Variant]) -> int:
    ready = {v.type for v in variants if v.status == ProcessStatus.ready and v.type != VariantType.original}
    return min(len(ready), 6)


def trend_pct(videos: list[RadarVideo], now: datetime, days: int) -> float:
    current = sum(v.views for v in videos if v.found_at >= now - timedelta(days=days))
    previous = sum(v.views for v in videos if now - timedelta(days=2 * days) <= v.found_at < now - timedelta(days=days))
    return round((current - previous) / previous * 100, 1) if previous else 0.0


def summarize(
    track: Track, videos: list[RadarVideo], variants: list[Variant], now: datetime | None = None, days: int = 30
) -> GoldmineItem | None:
    videos = counted([v for v in videos if v.track_id == track.id])
    if not videos:
        return None
    now = now or datetime.now(UTC)
    bars = demand(videos)
    return GoldmineItem(
        track_id=track.id,
        title=track.title,
        subtitle=f"single · {track.released_on.year}" if track.released_on else "single",
        unofficial_views=sum(v.views for v in videos),
        trend_pct=trend_pct(videos, now, days),
        top_variant=bars[0].variant_type,
        official_variants=official_count([v for v in variants if v.track_id == track.id]),
        videos_count=len(videos),
        channels_count=len({v.channel for v in videos}),
        demand=bars,
        content_id_claimed=any(v.status == RadarStatus.claimed for v in videos),
    )


def goldmine(
    tracks: list[Track], videos: list[RadarVideo], variants: list[Variant], now: datetime | None = None, days: int = 30
) -> list[GoldmineItem]:
    items = [summarize(t, videos, variants, now, days) for t in tracks]
    return sorted((i for i in items if i), key=lambda i: i.unofficial_views, reverse=True)
