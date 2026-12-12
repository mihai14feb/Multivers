"""Piesele: catalogul, încărcarea, variantele, clipurile, aprobarea și lansarea unei piese."""

import re
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError
from multivers_contracts import (
    AnalyzeJob,
    Approval,
    Clip,
    Job,
    JobKind,
    RadarScanJob,
    Release,
    ReleaseUpdate,
    SeparateJob,
    Track,
    TrackCreate,
    TrackUpdate,
    TrackListItem,
    Variant,
    VariantsRequest,
)

from .. import domain
from ..context import Ctx, get_ctx
from ..errors import ApiProblem
from ..services.jobs import new_id, now

router = APIRouter(tags=["piese"])

AUDIO_TYPES = {".wav": "audio/wav", ".flac": "audio/flac"}
VIDEO_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime"}


def footage_name(filename: str | None, default: str) -> str:
    """Numele fișierului, fără cale și fără caractere pe care stocarea le refuză (\\, :, ..)."""
    base = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    base = re.sub(r"[^\w.\- ()]+", "_", base).strip(" .")
    return base or default


def _ext(name: str | None, allowed: dict[str, str], what: str) -> str:
    ext = ("." + (name or "").rsplit(".", 1)[-1].lower()) if "." in (name or "") else ""
    if ext not in allowed:
        raise ApiProblem(415, "bad_file", f"{what} trebuie să fie {' sau '.join(e.lstrip('.').upper() for e in allowed)}. Exportă-l așa și încearcă din nou.")
    return ext


async def _read_limited(ctx: Ctx, upload: UploadFile) -> bytes:
    data = await upload.read()
    if len(data) > ctx.settings.max_upload_mb * 1024 * 1024:
        raise ApiProblem(413, "too_large", f"Fișierul depășește {ctx.settings.max_upload_mb} MB. Trimite o versiune mai mică.")
    if not data:
        raise ApiProblem(400, "empty_file", "Fișierul e gol. Alege din nou masterul.")
    return data


@router.get("/tracks", response_model=list[TrackListItem])
def list_tracks(ctx: Ctx = Depends(get_ctx)):
    tracks = sorted(ctx.store.list("track", Track), key=lambda t: t.updated_at, reverse=True)
    return [domain.track_item(ctx, t) for t in tracks]


@router.post("/tracks", response_model=Track, status_code=201)
async def upload_track(
    master: UploadFile = File(..., description="Masterul, WAV sau FLAC"),
    title: str = Form(...),
    artist: str = Form(...),
    isrc: str | None = Form(None),
    released_on: date | None = Form(None),
    ctx: Ctx = Depends(get_ctx),
):
    isrc = (isrc or "").strip().upper() or None
    try:
        meta = TrackCreate(title=title.strip(), artist=artist.strip(), isrc=isrc, released_on=released_on)
    except ValidationError as exc:
        field = str(exc.errors()[0]["loc"][0])
        hint = {"isrc": "ISRC-ul nu e valid. Scrie-l ca pe eticheta piesei, de exemplu RO-A12-26-00900.",
                "title": "Scrie titlul piesei.", "artist": "Scrie numele artistului."}
        raise ApiProblem(422, "invalid", hint.get(field, f"Câmpul „{field}” nu e valid. Corectează-l și trimite din nou.")) from None
    ext = _ext(master.filename, AUDIO_TYPES, "Masterul")
    data = await _read_limited(ctx, master)
    tid, t = new_id("trk"), now()
    track = Track(id=tid, title=meta.title, artist=meta.artist, isrc=meta.isrc, released_on=meta.released_on,
                  master_key=f"tracks/{tid}/master{ext}", created_at=t, updated_at=t)
    await run_in_threadpool(ctx.files.put, track.master_key, data, AUDIO_TYPES[ext])
    ctx.store.put("track", track)
    ctx.jobs.create(JobKind.analyze, track_id=tid, target_id=tid, payload=AnalyzeJob(track=track), step="Analiză: tempo și tonalitate")
    ctx.jobs.create(JobKind.separate, track_id=tid, target_id=tid, payload=SeparateJob(track=track), step="Separare piste")
    ctx.jobs.create(JobKind.radar_scan, track_id=tid, target_id=tid, payload=RadarScanJob(track=track), step="Caut variante neoficiale")
    return track


@router.get("/tracks/{track_id}", response_model=Track)
def get_track(track_id: str, ctx: Ctx = Depends(get_ctx)):
    return domain.get_track(ctx, track_id)


@router.patch("/tracks/{track_id}", response_model=Track)
def update_track(track_id: str, body: TrackUpdate, ctx: Ctx = Depends(get_ctx)):
    track = domain.get_track(ctx, track_id)
    changes = body.model_dump(exclude_unset=True)
    for field in ("title", "artist"):
        if field in changes and changes[field] is None:
            raise ApiProblem(422, "invalid", "Titlul și artistul nu pot rămâne goale.")
    return domain.update_track(ctx, track, changes)


@router.post("/tracks/{track_id}/footage", response_model=Track)
async def upload_footage(track_id: str, files: list[UploadFile] = File(..., description="Clipurile artistului, MP4 sau MOV"),
                         ctx: Ctx = Depends(get_ctx)):
    track = domain.get_track(ctx, track_id)
    keys = list(track.footage_keys)
    for f in files:
        ext = _ext(f.filename, VIDEO_TYPES, "Clipul")
        data = await _read_limited(ctx, f)
        name = footage_name(f.filename, f"clip{len(keys) + 1}{ext}")
        key = f"tracks/{track_id}/footage/{name}"
        await run_in_threadpool(ctx.files.put, key, data, VIDEO_TYPES[ext])
        if key not in keys:
            keys.append(key)
    track = track.model_copy(update={"footage_keys": keys, "updated_at": now()})
    ctx.store.put("track", track)
    return track


@router.get("/tracks/{track_id}/jobs", response_model=list[Job])
def track_jobs(track_id: str, ctx: Ctx = Depends(get_ctx)):
    domain.get_track(ctx, track_id)
    jobs = [ctx.jobs.sync(j.id) or j for j in ctx.store.list("job", Job, track_id=track_id)]
    return sorted(jobs, key=lambda j: j.created_at, reverse=True)


@router.get("/tracks/{track_id}/variants", response_model=list[Variant])
def track_variants(track_id: str, ctx: Ctx = Depends(get_ctx)):
    domain.get_track(ctx, track_id)
    return domain.variants_of(ctx, track_id)


@router.post("/tracks/{track_id}/variants", response_model=list[Job], status_code=202)
def start_variants(track_id: str, body: VariantsRequest, background: BackgroundTasks, ctx: Ctx = Depends(get_ctx)):
    track = domain.get_track(ctx, track_id)
    jobs, pending = domain.start_variants(ctx, track, body)
    background.add_task(domain.write_and_enqueue_clips, ctx, track, pending, list(body.hook_langs))
    return jobs


@router.get("/tracks/{track_id}/clips", response_model=list[Clip])
def track_clips(track_id: str, ctx: Ctx = Depends(get_ctx)):
    domain.get_track(ctx, track_id)
    return ctx.store.list("clip", Clip, track_id=track_id)


@router.post("/tracks/{track_id}/approval", response_model=Approval, status_code=201)
def request_approval(track_id: str, ctx: Ctx = Depends(get_ctx)):
    return domain.create_approval(ctx, domain.get_track(ctx, track_id))


@router.get("/tracks/{track_id}/approval", response_model=Approval)
def current_approval(track_id: str, ctx: Ctx = Depends(get_ctx)):
    return domain.latest_approval(ctx, domain.get_track(ctx, track_id))


@router.get("/tracks/{track_id}/release", response_model=Release)
def get_release(track_id: str, ctx: Ctx = Depends(get_ctx)):
    return domain.build_release(ctx, domain.get_track(ctx, track_id))


@router.patch("/tracks/{track_id}/release", response_model=Release)
def update_release(track_id: str, body: ReleaseUpdate, ctx: Ctx = Depends(get_ctx)):
    track = domain.get_track(ctx, track_id)
    release = domain.build_release(ctx, track)
    stored = ctx.store.get("release", release.id, Release)
    changes = body.model_dump(exclude_unset=True)
    # în items rămân doar alegerile omului (Canvas, Content ID); restul se calculează la fiecare citire
    changes["items"] = body.items if "items" in changes else (stored.items if stored else [])
    release = release.model_copy(update=changes)
    ctx.store.put("release", release)
    return domain.build_release(ctx, track)


@router.post("/tracks/{track_id}/release/export", response_model=Job, status_code=202)
def export_release(track_id: str, ctx: Ctx = Depends(get_ctx)):
    return domain.export_release(ctx, domain.get_track(ctx, track_id))


@router.post("/tracks/{track_id}/radar/scan", response_model=Job, status_code=202)
def scan_radar(track_id: str, ctx: Ctx = Depends(get_ctx)):
    track = domain.get_track(ctx, track_id)
    return ctx.jobs.create(JobKind.radar_scan, track_id=track_id, target_id=track_id, payload=RadarScanJob(track=track),
                           step="Caut variante neoficiale")
