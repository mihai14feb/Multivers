from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from multivers_contracts import JobResult, RadarScanJob, RadarVideo, report

from .classify import Classifier
from .match import Fingerprint, dedupe, fingerprint, match_pct
from .search import QuotaExceeded, Searcher, YouTubeError

FIXTURES = Path(__file__).parent.parent / "fixtures"

AudioFor = Callable[[str], Path | None]


def saved(track_id: str, fixtures: Path = FIXTURES) -> list[RadarVideo] | None:
    path = fixtures / f"{track_id}.json"
    if not path.exists():
        return None
    return [RadarVideo.model_validate(r) for r in json.loads(path.read_text(encoding="utf-8"))]


def finish(redis, job_id: str, videos: list[RadarVideo], text: str) -> list[RadarVideo]:
    result = JobResult(kind="radar", data=[v.model_dump(mode="json") for v in videos])
    report(redis, job_id, status="done", progress=100, step=text, result=result)
    return videos


def run(
    job_id: str,
    job: RadarScanJob,
    redis,
    searcher: Searcher | None = None,
    classifier: Classifier | None = None,
    reference: Fingerprint | None = None,
    audio_for: AudioFor | None = None,
    now: datetime | None = None,
) -> list[RadarVideo]:
    def step(progress: int, text: str) -> None:
        report(redis, job_id, status="running", progress=progress, step=text)

    track = job.track
    if searcher is None and not os.environ.get("YOUTUBE_API_KEY") and (demo := saved(track.id)) is not None:
        return finish(redis, job_id, demo, f"Gata: {len(demo)} variante neoficiale, din rezultatele salvate")
    step(5, "Caut variantele pe YouTube")
    try:
        found = (searcher or Searcher()).search_track(track.title)
    except (QuotaExceeded, YouTubeError):
        if (demo := saved(track.id)) is None:
            raise
        found = None
    if found is None or not (found.from_api or found.from_cache):
        if (demo := saved(track.id)) is not None:
            return finish(redis, job_id, demo, f"YouTube nu e disponibil; {len(demo)} variante din rezultatele salvate")
        if found is None:
            raise YouTubeError("YouTube nu e disponibil.")
    step(40, "Clasific variantele")
    types = (classifier or Classifier()).classify(track.title, [(c.title, c.description) for c in found.candidates])
    kept = [(c, t) for c, t in zip(found.candidates, types) if t is not None]

    pct: dict[str, float] = {}
    if reference and audio_for:
        step(60, "Compar amprentele")
        fps: dict[str, Fingerprint] = {}
        for c, _ in kept:
            if path := audio_for(c.youtube_id):
                pct[c.youtube_id] = match_pct(reference, path)[0]
                fps[c.youtube_id] = fingerprint(path, 0, 30)
        step(85, "Scot videourile reurcate")
        drop = {d for dups in dedupe(fps, {c.youtube_id: c.views for c, _ in kept}).values() for d in dups}
        kept = [(c, t) for c, t in kept if c.youtube_id not in drop]

    when = now or datetime.now(UTC)
    videos = [
        RadarVideo(
            id=f"rdr_{c.youtube_id}",
            track_id=track.id,
            youtube_id=c.youtube_id,
            url=c.url,
            title=c.title,
            channel=c.channel,
            channel_subscribers=c.channel_subscribers,
            variant_type=t,
            match_pct=pct.get(c.youtube_id, 0.0),
            views=c.views or 0,
            found_at=when,
        )
        for c, t in kept
    ]
    done = f"Gata: {len(videos)} variante neoficiale"
    if found.skipped:
        done += f"; cota YouTube s-a terminat, am sărit: {', '.join(found.skipped)}"
    return finish(redis, job_id, videos, done)


def scan(job_id: str, payload: dict) -> None:
    import redis as redis_lib

    redis = redis_lib.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
    try:
        run(job_id, RadarScanJob.model_validate(payload), redis)
    except Exception as exc:
        report(redis, job_id, status="failed", progress=0, error=f"Radarul s-a oprit: {exc}")
        raise
