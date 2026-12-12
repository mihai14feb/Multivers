"""Cum vorbesc API-ul și worker-ele: ce funcție rulează fiecare coadă, ce primește și cum raportează.

Fiecare funcție de worker are semnătura:

    def render_variant(job_id: str, payload: dict) -> None

`payload` e JSON-ul modelului de payload de mai jos (VariantJob, ClipJob…). Worker-ul
nu citește baza de date: are în payload tot ce îi trebuie, citește și scrie fișiere
în stocare (`multivers_contracts.storage`) după cheile din contract și raportează cu `report()`. La final trimite
rezultatul (entitatea actualizată), pe care API-ul îl salvează.
"""

import json
from typing import Any, Literal, Protocol

from pydantic import Field

from .enums import JobKind, JobStatus, Queue
from .models import Clip, JobEvent, MashupRequest, Model, RadarVideo, Release, Track, Variant

# coada și funcția fiecărui tip de job (modul.funcție, importată de worker-ul RQ)
JOB_FUNCTIONS: dict[JobKind, tuple[Queue, str]] = {
    JobKind.analyze: (Queue.audio, "multivers_audio.worker.analyze"),
    JobKind.separate: (Queue.gpu, "multivers_audio.worker.separate"),
    JobKind.variant: (Queue.audio, "multivers_audio.worker.render_variant"),
    JobKind.mashup: (Queue.audio, "multivers_audio.worker.render_mashup"),
    JobKind.clip: (Queue.video, "multivers_render.worker.render_clip"),
    JobKind.release_export: (Queue.video, "multivers_render.worker.export_release"),
    JobKind.radar_scan: (Queue.radar, "multivers_radar.worker.scan"),
}


# --------------------------------------------------------------------------- ce primește fiecare worker


class AnalyzeJob(Model):
    """Tempo, tonalitate, durată. Rezultat: Track actualizat."""

    track: Track


class SeparateJob(Model):
    """Separă vocea și instrumentalul în tracks/{id}/stems/. Rezultat: Track (neschimbat)."""

    track: Track


class VariantJob(Model):
    """Randează varianta în variant.audio_key. Rezultat: Variant cu status ready, bpm, lufs, durată."""

    track: Track
    variant: Variant
    stems: dict[str, str] = Field(description="„vocals” și „instrumental” → cheile de stocare")


class ClipJob(Model):
    """Randează clipul 9:16 în clip.video_key și miniatura în clip.thumb_key. Rezultat: Clip cu status ready."""

    track: Track
    variant: Variant
    clip: Clip


class MashupJob(Model):
    """Rezultat: Variant de tip mashup, cu status ready."""

    request: MashupRequest
    track_a: Track
    track_b: Track
    variant: Variant


class ReleaseExportJob(Model):
    """Arhiva ZIP în release.package_key. Rezultat: Release cu package_key."""

    track: Track
    release: Release
    variants: list[Variant]
    clips: list[Clip]


class RadarScanJob(Model):
    """Caută variantele neoficiale ale piesei. Rezultat: listă de RadarVideo."""

    track: Track


STEMS = {"vocals": "tracks/{track_id}/stems/vocals.wav", "instrumental": "tracks/{track_id}/stems/instrumental.wav"}


def stem_keys(track_id: str) -> dict[str, str]:
    return {name: key.format(track_id=track_id) for name, key in STEMS.items()}


def manifest_bytes(release: Release) -> bytes:
    """Manifestul pachetului de lansare, exact octeții care se semnează cu ML-DSA.

    API-ul îl semnează, iar worker-ul de export îl pune în ZIP ca manifest.json,
    alături de manifest.sig. Aceeași funcție peste tot, ca semnătura să se verifice.
    """
    data = release.model_dump(mode="json", include={"id", "track_id", "items", "release_date", "release_time", "distributor"})
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


class JobResult(Model):
    kind: Literal["track", "variant", "clip", "release", "radar"]
    data: dict[str, Any] | list[dict[str, Any]]


# --------------------------------------------------------------------------- progresul


class RedisLike(Protocol):
    def pipeline(self) -> Any: ...


def job_key(job_id: str) -> str:
    return f"job:{job_id}"


def job_channel(job_id: str) -> str:
    return f"jobs:{job_id}"


def report(
    redis: RedisLike,
    job_id: str,
    *,
    status: JobStatus | str,
    progress: int,
    step: str | None = None,
    error: str | None = None,
    result: JobResult | None = None,
) -> None:
    """Scrie progresul în Redis (hash job:{id}) și îl anunță pe canalul jobs:{id}.

    Pasul și eroarea sunt texte în română, pentru interfață: „Separare piste”,
    „Fișierul master lipsește din stocare.”
    """
    event = JobEvent(job_id=job_id, status=JobStatus(status), step=step, progress=max(0, min(100, int(progress))), error=error)
    fields = {"status": event.status, "progress": event.progress, "step": step or "", "error": error or ""}
    if result is not None:
        fields["result"] = result.model_dump_json()
    pipe = redis.pipeline()
    pipe.hset(job_key(job_id), mapping=fields)
    pipe.publish(job_channel(job_id), event.model_dump_json())
    pipe.execute()


def parse_state(raw: dict) -> dict:
    """Hash-ul job:{id} citit din Redis (chei și valori bytes sau str) → dict curat."""
    out = {(k.decode() if isinstance(k, bytes) else k): (v.decode() if isinstance(v, bytes) else v) for k, v in raw.items()}
    if "progress" in out:
        out["progress"] = int(out["progress"])
    for k in ("step", "error"):
        if out.get(k) == "":
            out[k] = None
    if out.get("result"):
        out["result"] = json.loads(out["result"])
    return out
