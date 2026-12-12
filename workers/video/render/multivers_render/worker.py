"""Worker-ul din coada `video`.

    rq worker video --url $REDIS_URL
    rq worker -w rq.worker.SimpleWorker video --url redis://127.0.0.1:6379/0    # pe Windows

Funcțiile au semnătura din contract: `def nume(job_id: str, payload: dict) -> None`.
"""

import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from multivers_clips import best_start, cut_audio, cut_video, thumbnail
from multivers_contracts import ClipJob, JobResult, report
from multivers_contracts.enums import ProcessStatus
from multivers_contracts.storage import bucket_name, get_bytes, make_client, put_bytes

from . import remotion

# Propunere pentru contract (de confirmat cu Mihai): unde stă clipul artistului.
FOOTAGE_KEY = "tracks/{track_id}/footage/{source_file}"
THUMB_AT_SEC = 1.0  # hook-ul e așezat, caption-ul e pe ecran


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


def render_clip(job_id: str, payload: dict) -> None:
    """Randează clipul 9:16 în clip.video_key și miniatura în clip.thumb_key. Trimite Clip cu status ready."""
    redis = _redis()
    try:
        clip = _render_clip(redis, job_id, payload)
    except JobError as err:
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
    if not variant.audio_key:
        raise JobError("Varianta nu are încă fișier audio. Generează varianta, apoi clipul.")
    audio = _read_optional(store, bucket, variant.audio_key)
    if audio is None:
        raise JobError("Fișierul variantei lipsește din stocare. Generează varianta din nou.")

    with tempfile.TemporaryDirectory(prefix=f"mv-{clip.id}-") as tmp:
        work = Path(tmp)
        (work / "varianta.wav").write_bytes(audio)

        report(redis, job_id, status="running", progress=8, step="Aleg cele mai bune secunde")
        start = best_start(work / "varianta.wav", window_sec=clip.duration_sec)
        cut_audio(work / "varianta.wav", work / "audio.wav", start, clip.duration_sec)

        video_name = ""
        if clip.source_file:
            footage = _read_optional(store, bucket, FOOTAGE_KEY.format(track_id=clip.track_id, source_file=clip.source_file))
            if footage is not None:
                report(redis, job_id, status="running", progress=14, step="Tai clipul la 9:16")
                source = work / f"sursa{Path(clip.source_file).suffix or '.mp4'}"
                source.write_bytes(footage)
                cut_video(source, work / "video.mp4", clip.duration_sec)
                video_name = "video.mp4"

        hook = clip.hooks[0]
        props = {"audioUrl": "audio.wav", "videoUrl": video_name, "hookText": hook.text,
                 "caption": clip.caption_cta, "durationSec": clip.duration_sec, "lang": str(hook.lang)}

        def on_progress(pct: int) -> None:
            report(redis, job_id, status="running", progress=20 + round(pct * 0.7), step=f"Randez clipul · {pct} %")

        report(redis, job_id, status="running", progress=20, step="Pornesc randarea")
        output = work / "clip.mp4"
        remotion.render(remotion.composition_for(clip.template_style), props, work, output, on_progress)

        report(redis, job_id, status="running", progress=93, step="Salvez clipul și miniatura")
        thumbnail(output, work / "thumb.jpg", at_sec=min(THUMB_AT_SEC, clip.duration_sec / 2))
        put_bytes(store, bucket, video_key, output.read_bytes(), "video/mp4")
        put_bytes(store, bucket, thumb_key, (work / "thumb.jpg").read_bytes(), "image/jpeg")

    return clip.model_copy(update={"status": ProcessStatus.ready, "start_sec": start, "video_key": video_key, "thumb_key": thumb_key})


def export_release(job_id: str, payload: dict) -> None:
    """Arhiva ZIP a pachetului de lansare. Urmează după demo."""
    report(_redis(), job_id, status="failed", progress=0,
           error="Exportul pachetului de lansare nu e gata încă. Clipurile și variantele se pot descărca separat.")
