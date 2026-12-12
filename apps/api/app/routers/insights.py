"""Aprobarea artistului, radarul, mina de aur și mashup-ul."""

from fastapi import APIRouter, Depends, Query
from multivers_contracts import (
    Approval,
    ApprovalSubmit,
    GoldmineItem,
    Job,
    JobKind,
    MashupFit,
    MashupJob,
    MashupRequest,
    ProcessStatus,
    RadarActionIn,
    RadarStatus,
    RadarVideo,
    Track,
    Variant,
    VariantParams,
)

from .. import domain
from ..context import Ctx, get_ctx
from ..errors import ApiProblem, not_found
from ..services import music
from ..services.jobs import new_id, now

router = APIRouter(tags=["aprobare, radar, mina de aur, mashup"])

ACTION_STATUS = {"claim": RadarStatus.claimed, "partner": RadarStatus.partner,
                 "takedown": RadarStatus.takedown, "ignore": RadarStatus.ignored}


@router.get("/approvals/{token}", response_model=Approval)
def get_approval(token: str, ctx: Ctx = Depends(get_ctx)):
    return domain.get_approval(ctx, token)


@router.post("/approvals/{token}", response_model=Approval)
def submit_approval(token: str, body: ApprovalSubmit, ctx: Ctx = Depends(get_ctx)):
    return domain.submit_approval(ctx, token, body)


@router.get("/radar", response_model=list[RadarVideo])
def list_radar(track_id: str | None = None, status: RadarStatus | None = None, ctx: Ctx = Depends(get_ctx)):
    videos = ctx.store.list("radar", RadarVideo, track_id=track_id)
    if status:
        videos = [v for v in videos if v.status == status]
    return sorted(videos, key=lambda v: v.found_at, reverse=True)


@router.post("/radar/{video_id}/action", response_model=RadarVideo)
def radar_action(video_id: str, body: RadarActionIn, ctx: Ctx = Depends(get_ctx)):
    video = ctx.store.get("radar", video_id, RadarVideo)
    if video is None:
        raise not_found("videoul", video_id)
    video = video.model_copy(update={"status": ACTION_STATUS[body.action]})
    ctx.store.put("radar", video)
    return video


@router.get("/goldmine", response_model=list[GoldmineItem])
def get_goldmine(days: int = Query(30, ge=1, le=365), ctx: Ctx = Depends(get_ctx)):
    return domain.goldmine(ctx)


@router.get("/mashups/fits", response_model=list[MashupFit])
def mashup_fits(track_a_id: str, ctx: Ctx = Depends(get_ctx)):
    a = domain.get_track(ctx, track_a_id)
    fits = [music.fit(a, b) for b in ctx.store.list("track", Track) if b.id != a.id]
    return sorted(fits, key=lambda f: f.score_pct, reverse=True)


@router.post("/mashups", response_model=Job, status_code=202)
def create_mashup(body: MashupRequest, ctx: Ctx = Depends(get_ctx)):
    if body.track_a_id == body.track_b_id:
        raise ApiProblem(422, "same_track", "Alege două piese diferite pentru mashup.")
    a, b = domain.get_track(ctx, body.track_a_id), domain.get_track(ctx, body.track_b_id)
    deps = domain.separate_dependency(ctx, a) + domain.separate_dependency(ctx, b)
    vid = new_id("var")
    variant = Variant(id=vid, track_id=a.id, type="mashup", params=VariantParams(), status=ProcessStatus.queued,
                      isrc=domain.variant_isrc(a, "mashup"), title_at_distributor=f"{a.title} x {b.title} (Mashup)",
                      audio_key=f"tracks/{a.id}/variants/mashup_{vid}.wav", created_at=now())
    ctx.store.put("variant", variant)
    return ctx.jobs.create(JobKind.mashup, track_id=a.id, target_id=vid, step="Aliniez piesele",
                           payload=MashupJob(request=body, track_a=a, track_b=b, variant=variant), depends_on=deps)
