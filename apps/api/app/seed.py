"""Datele demo („Noapte pe A2” și restul catalogului), din packages/contracts/mocks."""

import importlib.util
import json
from pathlib import Path

from multivers_contracts import (
    DEFAULT_PARAMS,
    Approval,
    Clip,
    GoldmineItem,
    Job,
    ProcessStatus,
    RadarVideo,
    Release,
    Track,
    TrackListItem,
    Variant,
    VariantParams,
    job_key,
    report,
)

from .context import Ctx
from .domain import TITLES, variant_isrc

MOCKS = Path(__file__).resolve().parents[3] / "packages" / "contracts" / "mocks"


def _load(name: str):
    return json.loads((MOCKS / name).read_text(encoding="utf-8"))


def seed(ctx: Ctx) -> int:
    """Încarcă datele demo. Întoarce câte înregistrări a scris."""
    n = 0
    detailed = {v["id"]: v for v in _load("variants_noapte.json")}
    for row in _load("tracks.json"):
        item = TrackListItem.model_validate(row)
        ctx.store.put("track", item.track)
        n += 1
        if item.track.id == "trk_noapte":
            continue
        for brief in item.variants:  # restul pieselor primesc variante fără fișiere, ca în catalog
            v = Variant(id=f"var_{item.track.id.removeprefix('trk_')}_{brief.type}", track_id=item.track.id, type=brief.type,
                        params=DEFAULT_PARAMS.get(brief.type, VariantParams()), status=brief.status, approval=brief.approval,
                        isrc=variant_isrc(item.track, brief.type), title_at_distributor=f"{item.track.title} ({TITLES[brief.type]})",
                        created_at=item.track.created_at)
            ctx.store.put("variant", v)
            n += 1
    for row in detailed.values():
        ctx.store.put("variant", Variant.model_validate(row))
        n += 1
    for row in _load("clips_noapte.json"):
        ctx.store.put("clip", Clip.model_validate(row))
        n += 1
    for row in _load("radar.json"):
        ctx.store.put("radar", RadarVideo.model_validate(row))
        n += 1
    for row in _load("goldmine.json"):
        g = GoldmineItem.model_validate(row)
        ctx.store.put("goldmine", g, id=g.track_id, track_id=g.track_id)
        n += 1
    approval = Approval.model_validate(_load("approval.json"))
    ctx.store.put("approval", approval, id=approval.token)
    release = Release.model_validate(_load("release_noapte.json"))
    ctx.store.put("release", release)
    job = Job.model_validate(_load("job_karaoke.json"))
    ctx.store.put("job", job)
    report(ctx.redis, job.id, status=job.status, progress=job.progress, step=job.step)
    return n + 3


def restore_demo_job(ctx: Ctx) -> None:
    """Job-ul demo („karaoke, 64 %”) nu are worker. După o repornire a lui Redis îi rescrie starea, ca să nu pară pierdut."""
    if not ctx.settings.seed_demo or not MOCKS.exists():
        return
    mock = Job.model_validate(_load("job_karaoke.json"))
    stored = ctx.store.get("job", mock.id, Job)
    if stored is not None and stored.status == mock.status and not ctx.redis.exists(job_key(mock.id)):
        report(ctx.redis, mock.id, status=mock.status, progress=mock.progress, step=mock.step)


def restore_demo_media(ctx: Ctx) -> int:
    """Clipurile gata din datele demo au video și miniatură în stocare; fără ele, butonul de redare n-are ce porni.

    Pune clipul de rezervă din scripts/demo_media.py („Clip simulat”) unde fișierul lipsește. Întoarce câte a scris.
    """
    if not ctx.settings.seed_demo or not MOCKS.exists():
        return 0
    path = MOCKS.parents[2] / "scripts" / "demo_media.py"
    spec = importlib.util.spec_from_file_location("demo_media", path)
    if spec is None or spec.loader is None:
        return 0
    media = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(media)
    written = 0
    for row in _load("clips_noapte.json"):
        clip = ctx.store.get("clip", row["id"], Clip)
        if clip is None or clip.status != ProcessStatus.ready:
            continue
        for key, data, kind in ((clip.video_key, media.CLIP_MP4, "video/mp4"), (clip.thumb_key, media.THUMB_JPG, "image/jpeg")):
            if key and not ctx.files.exists(key):
                ctx.files.put(key, data, kind)
                written += 1
    return written


def seed_if_empty(ctx: Ctx) -> bool:
    if ctx.settings.seed_demo and ctx.store.is_empty() and MOCKS.exists():
        seed(ctx)
        return True
    return False


__all__ = ["restore_demo_media", "seed", "seed_if_empty", "Track"]
