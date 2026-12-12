"""Variantele, clipurile și job-urile luate individual, plus fișierele lor."""

import asyncio

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from multivers_contracts import (
    Clip,
    ClipUpdate,
    Job,
    JobEvent,
    JobStatus,
    ProcessStatus,
    Release,
    Variant,
    VariantUpdate,
    job_channel,
)
from sse_starlette.sse import EventSourceResponse

from .. import domain
from ..context import Ctx, get_ctx
from ..errors import ApiProblem, not_found
from ..services.jobs import event_json

router = APIRouter(tags=["variante, clipuri, job-uri"])
FINISHED = {JobStatus.done, JobStatus.failed, "done", "failed"}


@router.get("/variants/{variant_id}", response_model=Variant)
def get_variant(variant_id: str, ctx: Ctx = Depends(get_ctx)):
    return domain.get_variant(ctx, variant_id)


@router.patch("/variants/{variant_id}", response_model=Job, status_code=202)
def update_variant(variant_id: str, body: VariantUpdate, ctx: Ctx = Depends(get_ctx)):
    return domain.rerender_variant(ctx, domain.get_variant(ctx, variant_id), body.params)


@router.get("/clips/{clip_id}", response_model=Clip)
def get_clip(clip_id: str, ctx: Ctx = Depends(get_ctx)):
    return domain.get_clip(ctx, clip_id)


@router.patch("/clips/{clip_id}", response_model=Clip)
def update_clip(clip_id: str, body: ClipUpdate, ctx: Ctx = Depends(get_ctx)):
    clip = domain.get_clip(ctx, clip_id)
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    if "hooks" in changes:
        changes["hooks"] = body.hooks
    return domain.rerender_clip(ctx, clip.model_copy(update=changes))


@router.post("/clips/{clip_id}/hooks", response_model=Clip)
async def new_hook(clip_id: str, ctx: Ctx = Depends(get_ctx)):
    clip = domain.get_clip(ctx, clip_id)
    track = domain.get_track(ctx, clip.track_id)
    variant = domain.get_variant(ctx, clip.variant_id)
    langs = [h.lang for h in clip.hooks] or ["ro"]
    copies = await run_in_threadpool(ctx.writer.write, track, [variant.type], langs)
    copy = copies[variant.type]
    clip = clip.model_copy(update={"hooks": copy.hooks, "caption_cta": copy.caption_cta})
    return await run_in_threadpool(domain.rerender_clip, ctx, clip)


@router.get("/jobs/{job_id}", response_model=Job)
def get_job(job_id: str, ctx: Ctx = Depends(get_ctx)):
    job = ctx.jobs.sync(job_id)
    if job is None:
        raise not_found("job-ul", job_id)
    return job


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, request: Request, ctx: Ctx = Depends(get_ctx)):
    """Progresul unui job, live (SSE). Fiecare mesaj e un JobEvent; fluxul se închide la done sau failed."""
    job = await run_in_threadpool(ctx.jobs.sync, job_id)
    if job is None:
        raise not_found("job-ul", job_id)

    async def stream():
        yield {"event": "job", "data": event_json(job)}
        if job.status in FINISHED:
            return
        pubsub = ctx.aredis.pubsub()
        await pubsub.subscribe(job_channel(job_id))
        try:
            # s-ar fi putut termina între prima citire și abonare
            again = await run_in_threadpool(ctx.jobs.sync, job_id)
            if again and again.status in FINISHED:
                yield {"event": "job", "data": event_json(again)}
                return
            while not await request.is_disconnected():
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if msg is None:
                    await asyncio.sleep(0.05)
                    continue
                event = JobEvent.model_validate_json(msg["data"])
                yield {"event": "job", "data": event.model_dump_json()}
                if event.status in FINISHED:
                    await run_in_threadpool(ctx.jobs.sync, job_id)
                    return
        finally:
            await pubsub.unsubscribe(job_channel(job_id))
            await pubsub.aclose()

    return EventSourceResponse(stream(), ping=15)


# --------------------------------------------------------------------------- fișiere


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """„bytes=a-b”, „bytes=a-” sau „bytes=-n” → (start, end) inclusiv.

    None: fără interval sau antet de neînțeles (se trimite tot fișierul). ValueError: interval în afara fișierului.
    """
    unit, _, spec = (header or "").strip().partition("=")
    first, dash, last = spec.strip().partition("-")
    well_formed = (unit.lower() == "bytes" and dash and (first.isdigit() or last.isdigit())
                   and all(part == "" or part.isdigit() for part in (first, last)))
    if not well_formed:
        return None
    if first == "":  # ultimii n octeți
        if int(last) == 0 or size == 0:
            raise ValueError(header)
        return max(0, size - int(last)), size - 1
    start, end = int(first), int(last) if last else size - 1
    if start >= size or end < start:
        raise ValueError(header)
    return start, min(end, size - 1)


async def _file(ctx: Ctx, request: Request, key: str | None, media_type: str, missing: str) -> Response:
    """Trimite fișierul, întreg sau pe bucăți (Range): playerele audio și video, mai ales pe iPhone, cer bucăți."""
    if not key:
        raise ApiProblem(404, "not_ready", missing)
    try:
        data = await run_in_threadpool(ctx.files.get, key)
    except Exception:
        raise ApiProblem(404, "not_ready", missing) from None
    headers = {"Cache-Control": "private, max-age=60", "Accept-Ranges": "bytes"}
    try:
        rng = byte_range(request.headers.get("range"), len(data))
    except ValueError:
        return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{len(data)}"})
    if rng is None:
        return Response(content=data, media_type=media_type, headers=headers)
    start, end = rng
    headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
    return Response(content=data[start:end + 1], status_code=206, media_type=media_type, headers=headers)


@router.get("/tracks/{track_id}/master")
async def master_audio(track_id: str, request: Request, ctx: Ctx = Depends(get_ctx)):
    track = domain.get_track(ctx, track_id)
    media = "audio/flac" if track.master_key.endswith(".flac") else "audio/wav"
    return await _file(ctx, request, track.master_key, media, "Masterul nu e în stocare. Încarcă-l din nou.")


@router.get("/variants/{variant_id}/audio")
async def variant_audio(variant_id: str, request: Request, ctx: Ctx = Depends(get_ctx)):
    v = domain.get_variant(ctx, variant_id)
    key = v.audio_key if v.status == ProcessStatus.ready else None
    return await _file(ctx, request, key, "audio/wav", "Varianta nu e gata încă. Așteaptă să se termine randarea.")


@router.get("/clips/{clip_id}/video")
async def clip_video(clip_id: str, request: Request, ctx: Ctx = Depends(get_ctx)):
    c = domain.get_clip(ctx, clip_id)
    key = c.video_key if c.status == ProcessStatus.ready else None
    return await _file(ctx, request, key, "video/mp4", "Clipul nu e gata încă. Așteaptă să se termine randarea.")


@router.get("/clips/{clip_id}/thumb")
async def clip_thumb(clip_id: str, request: Request, ctx: Ctx = Depends(get_ctx)):
    c = domain.get_clip(ctx, clip_id)
    key = c.thumb_key if c.status == ProcessStatus.ready else None
    return await _file(ctx, request, key, "image/jpeg", "Miniatura nu e gata încă.")


@router.get("/tracks/{track_id}/release/download")
async def release_download(track_id: str, request: Request, ctx: Ctx = Depends(get_ctx)):
    domain.get_track(ctx, track_id)
    stored = ctx.store.get("release", f"rel_{track_id.removeprefix('trk_')}", Release)
    resp = await _file(ctx, request, stored.package_key if stored else None, "application/zip",
                       "Pachetul nu e gata. Apasă întâi „Descarcă pachetul” și așteaptă exportul.")
    resp.headers["Content-Disposition"] = f'attachment; filename="{track_id}-pachet.zip"'
    return resp
