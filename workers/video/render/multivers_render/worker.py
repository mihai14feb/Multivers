"""Worker-ul din coada `video`.

    rq worker video --url $REDIS_URL
    rq worker -w rq.worker.SimpleWorker video --url redis://127.0.0.1:6379/0    # pe Windows

Funcțiile au semnătura din contract: `def nume(job_id: str, payload: dict) -> None`.
"""

import io
import os
import re
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from multivers_clips import best_start, cut_audio, cut_video, thumbnail
from multivers_clips.cut import probe_duration
from multivers_contracts import ClipJob, JobResult, ReleaseExportJob, manifest_bytes, report
from multivers_contracts.enums import ProcessStatus
from multivers_contracts.storage import bucket_name, get_bytes, make_client, put_bytes

from . import remotion

THUMB_AT_SEC = 1.0  # hook-ul e așezat, caption-ul e pe ecran
MIN_CLIP_SEC = 3.0
HOOK_LANG = "ro"  # hook-ul de pe video: româna dacă există, altfel primul din listă


@lru_cache(maxsize=1)
def _redis() -> Any:
    from redis import Redis

    return Redis.from_url(os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0"))


@lru_cache(maxsize=1)
def _storage() -> tuple[Any, str]:
    return make_client(), bucket_name()


class JobError(Exception):
    """Eroare cu mesaj pentru interfață, în română, cu soluția."""


def _read_optional(store: Any, bucket: str, key: str) -> bytes | None:
    try:
        return get_bytes(store, bucket, key)
    except FileNotFoundError:
        return None
    except Exception as err:  # S3: obiectul lipsă vine ca S3Error cu codul NoSuchKey
        if getattr(err, "code", "") in ("NoSuchKey", "NoSuchObject"):
            return None
        raise


def pick_hook(hooks: list):
    """Hook-ul pus pe video: cel în română, dacă există; altfel primul."""
    return next((h for h in hooks if str(h.lang) == HOOK_LANG), hooks[0])


def footage_key(footage_keys: list[str], source_file: str | None) -> str | None:
    """Cheia filmării artistului: cea din track.footage_keys care se termină în /{source_file}."""
    if not source_file:
        return None
    return next((key for key in footage_keys if key.endswith(f"/{source_file}")), None)


def render_clip(job_id: str, payload: dict) -> None:
    """Randează clipul 9:16 în clip.video_key și miniatura în clip.thumb_key. Trimite Clip cu status ready."""
    redis = _redis()
    try:
        clip = _render_clip(redis, job_id, payload)
    except (JobError, remotion.ToolMissing) as err:
        report(redis, job_id, status="failed", progress=0, error=str(err))
        raise
    except Exception as err:
        report(redis, job_id, status="failed", progress=0,
               error=f"Clipul nu s-a putut randa: {err}. Încearcă din nou; dacă se repetă, spune-i lui Andrei.")
        raise
    report(redis, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="clip", data=clip.model_dump(mode="json")))


def _render_clip(redis: Any, job_id: str, payload: dict):
    job = ClipJob.model_validate(payload)
    clip, variant = job.clip, job.variant
    store, bucket = _storage()
    video_key = clip.video_key or f"tracks/{clip.track_id}/clips/{clip.id}.mp4"
    thumb_key = clip.thumb_key or f"tracks/{clip.track_id}/clips/{clip.id}.jpg"

    report(redis, job_id, status="running", progress=3, step="Pregătesc materialul")
    remotion.require_tools()
    if not variant.audio_key:
        raise JobError("Varianta nu are încă fișier audio. Generează varianta, apoi clipul.")
    audio = _read_optional(store, bucket, variant.audio_key)
    if audio is None:
        raise JobError("Fișierul variantei lipsește din stocare. Generează varianta din nou.")

    with tempfile.TemporaryDirectory(prefix=f"mv-{clip.id}-") as tmp:
        work = Path(tmp)
        (work / "varianta.wav").write_bytes(audio)

        report(redis, job_id, status="running", progress=8, step="Aleg cele mai bune secunde")
        # o variantă mai scurtă decât clipul: clipul se oprește odată cu ea, fără liniște la final
        duration = min(clip.duration_sec, probe_duration(work / "varianta.wav"))
        if duration < MIN_CLIP_SEC:
            raise JobError(f"Varianta are sub {MIN_CLIP_SEC:.0f} secunde, prea puțin pentru un clip. Verifică fișierul variantei.")
        start = best_start(work / "varianta.wav", window_sec=duration)
        cut_audio(work / "varianta.wav", work / "audio.wav", start, duration)

        video_name = ""
        key = footage_key(job.track.footage_keys, clip.source_file)
        footage = _read_optional(store, bucket, key) if key else None
        if footage is not None:
            report(redis, job_id, status="running", progress=14, step="Tai clipul la 9:16")
            source = work / f"sursa{Path(key).suffix or '.mp4'}"
            source.write_bytes(footage)
            cut_video(source, work / "video.mp4", duration)
            video_name = "video.mp4"

        hook = pick_hook(clip.hooks)
        props = {"audioUrl": "audio.wav", "videoUrl": video_name, "hookText": hook.text,
                 "caption": clip.caption_cta, "durationSec": duration, "lang": str(hook.lang)}

        def on_progress(pct: int) -> None:
            report(redis, job_id, status="running", progress=20 + round(pct * 0.7), step=f"Randez clipul · {pct} %")

        report(redis, job_id, status="running", progress=20, step="Pornesc randarea")
        output = work / "clip.mp4"
        remotion.render(remotion.composition_for(clip.template_style), props, work, output, on_progress)

        report(redis, job_id, status="running", progress=93, step="Salvez clipul și miniatura")
        thumbnail(output, work / "thumb.jpg", at_sec=min(THUMB_AT_SEC, duration / 2))
        put_bytes(store, bucket, video_key, output.read_bytes(), "video/mp4")
        put_bytes(store, bucket, thumb_key, (work / "thumb.jpg").read_bytes(), "image/jpeg")

    # API-ul ia din rezultat doar status, start_sec, video_key și thumb_key; restul rămâne cum l-a editat omul.
    return clip.model_copy(update={"status": ProcessStatus.ready, "start_sec": start, "video_key": video_key, "thumb_key": thumb_key})


def _file_name(text: str) -> str:
    return re.sub(r"[^\w\- .()+]", "", text, flags=re.UNICODE).strip() or "fisier"


def export_release(job_id: str, payload: dict) -> None:
    """Arhiva ZIP a pachetului de lansare, în release.package_key. Trimite Release cu package_key.

    În ZIP: manifest.json (exact octeții semnați), manifest.sig, audio/ și clipuri/.
    Aceeași alcătuire ca în scripts/worker_demo.py.
    """
    redis = _redis()
    try:
        release = _export_release(redis, job_id, payload)
    except Exception as err:
        report(redis, job_id, status="failed", progress=0,
               error=f"Pachetul de lansare nu s-a putut face: {err}. Încearcă din nou; dacă se repetă, spune-i lui Andrei.")
        raise
    report(redis, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="release", data=release.model_dump(mode="json")))


def _export_release(redis: Any, job_id: str, payload: dict):
    job = ReleaseExportJob.model_validate(payload)
    release = job.release
    store, bucket = _storage()
    report(redis, job_id, status="running", progress=10, step="Pregătesc pachetul")
    variants = {v.id: v for v in job.variants}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", manifest_bytes(release))
        if release.manifest_signature:
            z.writestr("manifest.sig", release.manifest_signature)  # ML-DSA-65, base64
        report(redis, job_id, status="running", progress=40, step="Adaug variantele audio")
        for item in release.items:
            variant = variants.get(item.variant_id)
            data = _read_optional(store, bucket, variant.audio_key) if variant and variant.audio_key else None
            if data:
                z.writestr(f"audio/{_file_name(item.title_at_distributor)}.wav", data)
        report(redis, job_id, status="running", progress=70, step="Adaug clipurile")
        for clip in job.clips:
            data = _read_optional(store, bucket, clip.video_key) if clip.video_key else None
            if data:
                z.writestr(f"clipuri/{clip.id}.mp4", data)
    key = release.package_key or f"tracks/{release.track_id}/release/{release.id}.zip"
    report(redis, job_id, status="running", progress=90, step="Salvez pachetul")
    put_bytes(store, bucket, key, buf.getvalue(), "application/zip")
    return release.model_copy(update={"package_key": key})
