"""Logica Multivers: cum se pornesc variantele și clipurile, aprobarea, lansarea, mina de aur."""

import json
import re
import secrets
from collections import defaultdict
from datetime import timedelta

from multivers_contracts import (
    DEFAULT_PARAMS,
    Approval,
    ApprovalDecision,
    ApprovalItem,
    ApprovalSubmit,
    ChecklistItem,
    Clip,
    ClipJob,
    ClipLicense,
    DemandBar,
    GoldmineItem,
    Job,
    JobKind,
    JobStatus,
    ProcessStatus,
    RadarStatus,
    RadarVideo,
    Release,
    ReleaseExportJob,
    ReleaseItem,
    ReleaseStatus,
    Track,
    TrackListItem,
    Variant,
    VariantBrief,
    VariantJob,
    VariantParams,
    VariantsRequest,
    VariantType,
    VideoSource,
    manifest_bytes,
    stem_keys,
)

from .context import Ctx
from .errors import ApiProblem, not_found
from .services import signing
from .services.jobs import new_id, now

TITLES = {
    "sped_up": "Sped Up", "slowed_reverb": "Slowed + Reverb", "bass_boost": "Bass Boosted",
    "acapella": "Acapella", "karaoke": "Karaoke", "mashup": "Mashup",
}
ORDER = ["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke", "mashup"]


# --------------------------------------------------------------------------- citiri


def get_track(ctx: Ctx, track_id: str) -> Track:
    track = ctx.store.get("track", track_id, Track)
    if track is None:
        raise not_found("piesa", track_id)
    return track


def get_variant(ctx: Ctx, variant_id: str) -> Variant:
    v = ctx.store.get("variant", variant_id, Variant)
    if v is None:
        raise not_found("varianta", variant_id)
    return v


def get_clip(ctx: Ctx, clip_id: str) -> Clip:
    c = ctx.store.get("clip", clip_id, Clip)
    if c is None:
        raise not_found("clipul", clip_id)
    return c


def variants_of(ctx: Ctx, track_id: str) -> list[Variant]:
    vs = ctx.store.list("variant", Variant, track_id=track_id)
    return sorted(vs, key=lambda v: ORDER.index(v.type) if v.type in ORDER else 99)


def track_item(ctx: Ctx, track: Track) -> TrackListItem:
    variants = variants_of(ctx, track.id)
    radar = ctx.store.list("radar", RadarVideo, track_id=track.id)
    return TrackListItem(
        track=track,
        variants=[VariantBrief(type=v.type, status=v.status, approval=v.approval) for v in variants],
        clips_count=len(ctx.store.list("clip", Clip, track_id=track.id)),
        unofficial_count=sum(1 for r in radar if r.status == RadarStatus.new),
    )


# --------------------------------------------------------------------------- variante și clipuri


def variant_isrc(track: Track, vtype: str) -> str | None:
    """ISRC demo: următoarele coduri după cel al piesei, câte unul pe tip de variantă."""
    if not track.isrc:
        return None
    m = re.match(r"^([A-Z]{2})-?([A-Z0-9]{3})-?(\d{2})-?(\d{5})$", track.isrc)
    if not m:
        return None
    cc, reg, yy, num = m.groups()
    return f"{cc}-{reg}-{yy}-{int(num) + 1 + ORDER.index(vtype):05d}"


def separate_dependency(ctx: Ctx, track: Track) -> list[str]:
    """Variantele așteaptă separarea pistelor; dacă n-a pornit niciuna, o pornește."""
    from multivers_contracts import SeparateJob

    sep = ctx.jobs.latest(track.id, JobKind.separate)
    if sep is None:
        sep = ctx.jobs.create(JobKind.separate, track_id=track.id, target_id=track.id, payload=SeparateJob(track=track),
                              step="Separare piste")
    sep = ctx.jobs.sync(sep.id) or sep
    return [] if sep.status == JobStatus.done else [sep.id]


def active_variant_job(ctx: Ctx, variant: Variant) -> list[str]:
    """Job-ul care încă lucrează la această variantă; clipurile ei îl așteaptă."""
    if variant.status == ProcessStatus.ready:
        return []
    jobs = [j for j in ctx.store.list("job", Job, track_id=variant.track_id)
            if j.target_id == variant.id and j.kind in (JobKind.variant, JobKind.mashup)]
    jobs = [j for j in (ctx.jobs.sync(j.id) or j for j in jobs) if j.status in (JobStatus.queued, JobStatus.running)]
    return [max(jobs, key=lambda j: j.created_at).id] if jobs else []


def footage_for(track: Track, index: int) -> tuple[VideoSource, str | None, ClipLicense]:
    if track.footage_keys:
        key = track.footage_keys[index % len(track.footage_keys)]
        return VideoSource.artist, key.rsplit("/", 1)[-1], ClipLicense(provider="artist")
    return VideoSource.pexels, None, ClipLicense(provider="pexels")


def start_variants(ctx: Ctx, track: Track, req: VariantsRequest) -> tuple[list[Job], list[tuple[Clip, Variant, Job, str]]]:
    """Creează variantele și job-urile lor. Clipurile se întorc separat: textele lor le scrie Claude după răspuns."""
    deps = separate_dependency(ctx, track)
    existing = {v.type: v for v in variants_of(ctx, track.id)}
    clips_by_variant: dict[str, list[Clip]] = defaultdict(list)
    for c in ctx.store.list("clip", Clip, track_id=track.id):
        clips_by_variant[c.variant_id].append(c)
    jobs: list[Job] = []
    pending_clips: list[tuple[Clip, Variant, Job, str]] = []
    langs = req.hook_langs or ["ro"]
    for i, vtype in enumerate(t for t in req.types if t not in ("original", "mashup")):
        params = req.params.get(vtype) or DEFAULT_PARAMS.get(VariantType(vtype), VariantParams())
        old = existing.get(vtype)
        variant = Variant(
            id=old.id if old else new_id("var"), track_id=track.id, type=vtype, params=params,
            status=ProcessStatus.queued, approval=ApprovalDecision.pending, isrc=variant_isrc(track, vtype),
            title_at_distributor=f"{track.title} ({TITLES[vtype]})",
            audio_key=f"tracks/{track.id}/variants/{vtype}.wav", created_at=now(),
        )
        ctx.store.put("variant", variant)
        vjob = ctx.jobs.create(JobKind.variant, track_id=track.id, target_id=variant.id,
                               payload=VariantJob(track=track, variant=variant, stems=stem_keys(track.id)), depends_on=deps)
        jobs.append(vjob)
        old_clips = [c for c in clips_by_variant.get(variant.id, [])] if old else []
        for clip in old_clips:  # păstrează textele editate; doar se randează din nou pe noua variantă
            clip = clip.model_copy(update={"status": ProcessStatus.queued, "approval": ApprovalDecision.pending})
            ctx.store.put("clip", clip)
            jobs.append(ctx.jobs.create(JobKind.clip, track_id=track.id, target_id=clip.id,
                                        payload=ClipJob(track=track, variant=variant, clip=clip), depends_on=[vjob.id]))
        if req.generate_clips and not old_clips:
            from .services.claude import fallback_copy

            copy = fallback_copy(vtype, langs)
            source, source_file, lic = footage_for(track, i)
            cid = new_id("clp")
            clip = Clip(id=cid, track_id=track.id, variant_id=variant.id, template_style=copy.template_style,
                        hooks=copy.hooks, caption_cta=copy.caption_cta, source=source, source_file=source_file,
                        license=lic, start_sec=0, duration_sec=15, status=ProcessStatus.queued,
                        video_key=f"tracks/{track.id}/clips/{cid}.mp4", thumb_key=f"tracks/{track.id}/clips/{cid}.jpg")
            ctx.store.put("clip", clip)
            cjob = ctx.jobs.create(JobKind.clip, track_id=track.id, target_id=clip.id, payload=None, defer=True,
                                   step="Așteaptă varianta")
            jobs.append(cjob)
            pending_clips.append((clip, variant, cjob, vjob.id))
    return jobs, pending_clips


def write_and_enqueue_clips(ctx: Ctx, track: Track, pending: list[tuple[Clip, Variant, Job, str]], langs: list[str]) -> None:
    """Rulează după răspuns: Claude scrie textele, apoi clipurile intră în coada video."""
    if not pending:
        return
    copies = ctx.writer.write(track, [v.type for _, v, _, _ in pending], langs)
    for clip, variant, job, variant_job_id in pending:
        copy = copies.get(variant.type)
        if copy:
            clip = clip.model_copy(update={"hooks": copy.hooks, "caption_cta": copy.caption_cta, "template_style": copy.template_style})
            ctx.store.put("clip", clip)
        ctx.jobs.enqueue(job, ClipJob(track=track, variant=variant, clip=clip), [variant_job_id])


def rerender_clip(ctx: Ctx, clip: Clip) -> Clip:
    track = get_track(ctx, clip.track_id)
    variant = get_variant(ctx, clip.variant_id)
    clip = clip.model_copy(update={"status": ProcessStatus.queued, "approval": ApprovalDecision.pending})
    ctx.store.put("clip", clip)
    ctx.jobs.create(JobKind.clip, track_id=track.id, target_id=clip.id,
                    payload=ClipJob(track=track, variant=variant, clip=clip), depends_on=active_variant_job(ctx, variant))
    return clip


def rerender_variant(ctx: Ctx, variant: Variant, params: VariantParams) -> Job:
    track = get_track(ctx, variant.track_id)
    variant = variant.model_copy(update={"params": params, "status": ProcessStatus.queued, "approval": ApprovalDecision.pending})
    ctx.store.put("variant", variant)
    job = ctx.jobs.create(JobKind.variant, track_id=track.id, target_id=variant.id,
                          payload=VariantJob(track=track, variant=variant, stems=stem_keys(track.id)),
                          depends_on=separate_dependency(ctx, track))
    for clip in ctx.store.list("clip", Clip, track_id=track.id):
        if clip.variant_id == variant.id:
            clip = clip.model_copy(update={"status": ProcessStatus.queued, "approval": ApprovalDecision.pending})
            ctx.store.put("clip", clip)
            ctx.jobs.create(JobKind.clip, track_id=track.id, target_id=clip.id,
                            payload=ClipJob(track=track, variant=variant, clip=clip), depends_on=[job.id])
    return job


def update_track(ctx: Ctx, track: Track, changes: dict) -> Track:
    """Schimbă datele piesei și reface ISRC-ul și titlul de distribuitor ale variantelor."""
    track = track.model_copy(update={**changes, "updated_at": now()})
    ctx.store.put("track", track)
    for v in variants_of(ctx, track.id):
        if v.type in ("original", "mashup"):
            continue
        ctx.store.put("variant", v.model_copy(update={"isrc": variant_isrc(track, v.type),
                                                       "title_at_distributor": f"{track.title} ({TITLES[v.type]})"}))
    return track


# --------------------------------------------------------------------------- aprobare


def create_approval(ctx: Ctx, track: Track) -> Approval:
    variants = [v for v in variants_of(ctx, track.id) if v.type != "original" and v.status != ProcessStatus.failed]
    if not variants:
        raise ApiProblem(409, "no_variants", "Piesa nu are încă variante de aprobat. Generează variantele întâi.")
    t = now()
    approval = Approval(
        token=f"apv_{secrets.token_hex(16)}", track_id=track.id, track_title=track.title, requested_by="Manager label",
        # o variantă deja aprobată sau respinsă intră cu decizia ei; artistul o poate schimba
        items=[ApprovalItem(variant_id=v.id, variant_type=v.type, decision=v.approval) for v in variants],
        requested_at=t, expires_at=t + timedelta(days=7),
    )
    ctx.store.put("approval", approval, id=approval.token)
    return approval


def latest_approval(ctx: Ctx, track: Track) -> Approval:
    approvals = [a for a in ctx.store.list("approval", Approval, track_id=track.id)]
    if not approvals:
        raise ApiProblem(404, "not_found", "Piesa nu are încă o cerere de aprobare. Apasă „Cere aprobarea”.")
    return max(approvals, key=lambda a: a.requested_at)


def get_approval(ctx: Ctx, token: str) -> Approval:
    approval = ctx.store.get("approval", token, Approval)
    if approval is None:
        raise ApiProblem(404, "not_found", "Linkul de aprobare nu există. Cere unul nou de la label.")
    return approval


def approval_message(approval: Approval) -> bytes:
    data = {"token": approval.token, "track_id": approval.track_id,
            "items": [{"variant_id": i.variant_id, "decision": i.decision} for i in approval.items],
            "submitted_at": approval.submitted_at.isoformat() if approval.submitted_at else None}
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def submit_approval(ctx: Ctx, token: str, body: ApprovalSubmit) -> Approval:
    approval = get_approval(ctx, token)
    t = now()
    if approval.expires_at < t:
        raise ApiProblem(410, "expired", "Linkul de aprobare a expirat. Cere unul nou de la label.")
    if approval.submitted_at:
        raise ApiProblem(409, "already_submitted", "Răspunsul a fost deja trimis și semnat. Pentru schimbări, cere un link nou.")
    known = {i.variant_id for i in approval.items}
    decisions = {d.variant_id: d.decision for d in body.decisions}
    unknown = set(decisions) - known
    if unknown:
        raise ApiProblem(422, "unknown_variant", f"Varianta „{sorted(unknown)[0]}” nu face parte din această aprobare.")
    items = [i.model_copy(update={"decision": decisions[i.variant_id], "decided_at": t}) if i.variant_id in decisions else i
             for i in approval.items]
    approval = approval.model_copy(update={"items": items, "submitted_at": t})
    signature, key_id = signing.sign(approval_message(approval))
    approval = approval.model_copy(update={"signature": signature, "signer_key_id": key_id})
    ctx.store.put("approval", approval, id=approval.token)
    for item in items:
        if item.variant_id not in decisions:  # fără răspuns acum: varianta rămâne cum era
            continue
        v = ctx.store.get("variant", item.variant_id, Variant)
        if v:
            ctx.store.put("variant", v.model_copy(update={"approval": item.decision}))
            for clip in ctx.store.list("clip", Clip, track_id=v.track_id):
                if clip.variant_id == v.id:
                    ctx.store.put("clip", clip.model_copy(update={"approval": item.decision}))
    return approval


# --------------------------------------------------------------------------- lansare


def build_release(ctx: Ctx, track: Track) -> Release:
    stored = ctx.store.get("release", f"rel_{track.id.removeprefix('trk_')}", Release)
    overrides = {i.variant_id: i for i in (stored.items if stored else [])}
    clips = [c for c in ctx.store.list("clip", Clip, track_id=track.id) if c.status == ProcessStatus.ready]
    items = []
    rejected = 0
    for v in variants_of(ctx, track.id):
        if v.type == "original" or v.status != ProcessStatus.ready or not v.isrc:
            continue
        if v.approval == ApprovalDecision.rejected:  # artistul a spus nu: varianta nu pleacă la distribuitor
            rejected += 1
            continue
        canvas = next((c.id for c in clips if c.variant_id == v.id), None)
        prev = overrides.get(v.id)
        items.append(ReleaseItem(variant_id=v.id, variant_type=v.type, title_at_distributor=v.title_at_distributor or v.type,
                                 isrc=v.isrc, content_id=prev.content_id if prev else v.type != "acapella",
                                 canvas_clip_id=prev.canvas_clip_id if prev else canvas, approval=v.approval))
    n = len(items)
    approved = sum(1 for i in items if i.approval == ApprovalDecision.approved)
    edited = len(clips_waiting(ctx, track, items))
    canvases = sum(1 for i in items if i.canvas_clip_id)
    with_cid = sum(1 for i in items if i.content_id)
    signature = stored.manifest_signature if stored else None
    checklist = [
        ChecklistItem(key="isrc", label="ISRC pentru fiecare variantă", done=n > 0, detail=f"{n} / {n}"),
        ChecklistItem(key="canvas", label="Spotify Canvas din clipuri", done=canvases > 0,
                      detail=f"{canvases} {'clip' if canvases == 1 else 'clipuri'}"),
        ChecklistItem(key="content_id", label="Content ID pornit", done=with_cid > 0, detail=f"{with_cid} / {n}"),
        ChecklistItem(key="approval", label="Aprobarea artistului", done=n > 0 and approved == n and not edited,
                      detail=f"{approved} / {n}" + (f" · {rejected} {'respinsă' if rejected == 1 else 'respinse'}, în afara pachetului" if rejected else "")
                      + (f" · {edited} {'clip nevăzut' if edited == 1 else 'clipuri nevăzute'} de artist" if edited else "")),
        ChecklistItem(key="manifest", label="Manifest semnat (ML-DSA)", done=bool(signature),
                      detail="semnat" if signature else "după aprobare"),
    ]
    ready = all(c.done for c in checklist if c.key != "manifest")
    return Release(
        id=stored.id if stored else f"rel_{track.id.removeprefix('trk_')}", track_id=track.id, items=items,
        release_date=stored.release_date if stored else None, release_time=stored.release_time if stored else None,
        distributor=stored.distributor if stored else None, checklist=checklist,
        status=stored.status if stored and stored.status == ReleaseStatus.sent else (ReleaseStatus.ready if ready else ReleaseStatus.draft),
        manifest_signature=signature, package_key=stored.package_key if stored else None,
    )


def clips_waiting(ctx: Ctx, track: Track, items: list[ReleaseItem]) -> list[Clip]:
    """Clipurile variantelor aprobate pe care artistul nu le-a văzut: editate sau făcute după aprobare, poate încă în randare."""
    approved = {i.variant_id for i in items if i.approval == ApprovalDecision.approved}
    return [c for c in ctx.store.list("clip", Clip, track_id=track.id)
            if c.variant_id in approved and c.approval != ApprovalDecision.approved and c.status != ProcessStatus.failed]


def export_release(ctx: Ctx, track: Track) -> Job:
    release = build_release(ctx, track)
    if not release.items:
        if not track.isrc and any(v.status == ProcessStatus.ready for v in variants_of(ctx, track.id)):
            raise ApiProblem(409, "missing_isrc", "Piesa nu are ISRC, deci variantele nu pot primi coduri. "
                                                  "Adaugă ISRC-ul pe pagina de lansare.")
        if any(v.approval == ApprovalDecision.rejected and v.status == ProcessStatus.ready for v in variants_of(ctx, track.id)):
            raise ApiProblem(409, "all_rejected", "Artistul a respins toate variantele, deci pachetul ar fi gol. "
                                                  "Regenerează variantele și cere din nou aprobarea.")
        raise ApiProblem(409, "empty_release", "Nu există variante gata pentru lansare. Așteaptă să se termine randarea.")
    pending = [i for i in release.items if i.approval != ApprovalDecision.approved]
    if pending:
        one = len(pending) == 1
        raise ApiProblem(409, "not_approved", f"{len(pending)} {'variantă așteaptă' if one else 'variante așteaptă'} răspunsul artistului. "
                                              "Retrimite linkul de aprobare.")
    # un clip editat după aprobare nu pleacă până nu-l vede artistul; cererea nouă de aprobare îl acoperă
    if edited := clips_waiting(ctx, track, release.items):
        one = len(edited) == 1
        raise ApiProblem(409, "not_approved", f"{len(edited)} {'clip făcut sau editat' if one else 'clipuri făcute sau editate'} după aprobare "
                                              f"{'n-a fost văzut' if one else 'n-au fost văzute'} de artist. Retrimite linkul de aprobare.")
    signature, _ = signing.sign(manifest_bytes(release))
    release = release.model_copy(update={"manifest_signature": signature,
                                         "package_key": f"tracks/{track.id}/release/{release.id}.zip"})
    ctx.store.put("release", release)
    # în pachet intră doar variantele aprobate și clipurile lor
    in_release = {i.variant_id for i in release.items}
    ready_clips = [c for c in ctx.store.list("clip", Clip, track_id=track.id)
                   if c.status == ProcessStatus.ready and c.variant_id in in_release]
    return ctx.jobs.create(JobKind.release_export, track_id=track.id, target_id=release.id, step="Pregătesc pachetul",
                           payload=ReleaseExportJob(track=track, release=release,
                                                    variants=[v for v in variants_of(ctx, track.id) if v.id in in_release],
                                                    clips=ready_clips))


# --------------------------------------------------------------------------- mina de aur


AUDIO_CONFIRMED_PCT = 40.0  # același prag ca în workers/radar (AUDIO_MIN_PCT)


def radar_confirmed(video: RadarVideo) -> bool:
    """Confirmat după sunet: de amprenta audio sau de al doilea ascultător."""
    return video.audio_judge == "listener" or (video.audio_pct is not None and video.audio_pct >= AUDIO_CONFIRMED_PCT)


def goldmine(ctx: Ctx) -> list[GoldmineItem]:
    stored = ctx.store.list("goldmine", GoldmineItem)
    if stored:
        return sorted(stored, key=lambda g: g.unofficial_views, reverse=True)
    by_track: dict[str, list[RadarVideo]] = defaultdict(list)
    radar = ctx.store.list("radar", RadarVideo)
    # Piesele din care radarul a ascultat măcar un video: la ele intră în cifre doar ce e confirmat după sunet.
    # Restul (alte piese cu titlu asemănător, remixuri) rămân candidați în Radar până sunt ascultate.
    heard = {r.track_id for r in radar if r.audio_pct is not None or r.audio_judge}
    for r in radar:
        # o reîncărcare a piesei originale nu e o variantă cerută de fani: rămâne în Radar, nu intră în Mina de aur
        if r.status != RadarStatus.ignored and r.variant_type != "original" and (r.track_id not in heard or radar_confirmed(r)):
            by_track[r.track_id].append(r)
    out = []
    for track_id, videos in by_track.items():
        track = ctx.store.get("track", track_id, Track)
        if track is None:
            continue
        demand: dict[str, int] = defaultdict(int)
        for v in videos:
            demand[v.variant_type] += v.views
        bars = sorted(demand.items(), key=lambda kv: kv[1], reverse=True)
        official = sum(1 for v in variants_of(ctx, track_id) if v.status == ProcessStatus.ready and v.type != "original")
        year = track.released_on.year if track.released_on else ""
        out.append(GoldmineItem(
            track_id=track_id, title=track.title, subtitle=f"single · {year}".rstrip(" ·"),
            unofficial_views=sum(v.views for v in videos), trend_pct=0, top_variant=bars[0][0], official_variants=min(official, 6),
            videos_count=len(videos), channels_count=len({v.channel for v in videos}),
            demand=[DemandBar(variant_type=k, views=n) for k, n in bars],
            content_id_claimed=any(v.status == RadarStatus.claimed for v in videos),
            reuploads_count=len(reuploads := [r for r in radar if r.track_id == track_id and r.variant_type == "original"
                                               and r.status != RadarStatus.ignored and radar_confirmed(r)]),
            reuploads_views=sum(r.views for r in reuploads),
            candidates_count=sum(r.track_id == track_id and r.audio_pct is None and not r.audio_judge for r in radar) if track_id in heard else 0,
        ))
    return sorted(out, key=lambda g: g.unofficial_views, reverse=True)
