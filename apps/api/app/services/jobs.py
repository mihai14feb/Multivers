"""Job-urile: înregistrarea lor, punerea în cozile RQ și aplicarea rezultatelor trimise de worker-e."""

import json
import secrets
import threading
from collections.abc import Callable
from datetime import datetime, timezone

from multivers_contracts import (
    JOB_FUNCTIONS,
    Clip,
    Job,
    JobKind,
    JobResult,
    JobStatus,
    ProcessStatus,
    RadarStatus,
    RadarVideo,
    Release,
    Track,
    Variant,
    job_key,
    parse_state,
    report,
)
from pydantic import BaseModel

from ..store import Store

Enqueue = Callable[[JobKind, str, dict, list[str]], None]

RESULT_MODELS = {"track": Track, "variant": Variant, "clip": Clip, "release": Release, "radar": RadarVideo}

# câmpurile pe care le scrie worker-ul; restul rămân cum sunt în baza de date
WORKER_FIELDS: dict[str, set[str]] = {
    "track": {"bpm", "key", "duration_sec"},
    "variant": {"status", "audio_key", "bpm", "lufs", "duration_sec"},
    "clip": {"status", "start_sec", "video_key", "thumb_key", "source_file", "license"},  # sursa și licența: doar la filmarea de rezervă
    "release": {"package_key"},
}


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def now() -> datetime:
    return datetime.now(timezone.utc)


def rq_enqueue(redis_sync) -> Enqueue:
    from rq import Queue

    queues: dict[str, Queue] = {}

    def enqueue(kind: JobKind, job_id: str, payload: dict, depends_on: list[str]) -> None:
        qname, func = JOB_FUNCTIONS[kind]
        q = queues.setdefault(qname, Queue(qname, connection=redis_sync))
        q.enqueue(func, job_id, payload, job_id=job_id, depends_on=depends_on or None,
                  job_timeout=3600, result_ttl=86400, failure_ttl=86400)

    return enqueue


LOST = "Job-ul s-a pierdut: Redis a fost repornit înainte să se termine. Pornește-l din nou."
FINISHED = (JobStatus.done, JobStatus.failed)


class Jobs:
    def __init__(self, store: Store, redis, enqueue: Enqueue):
        self.store, self.redis, self._enqueue = store, redis, enqueue
        # sync citește, schimbă și scrie; ascultătorul și cererile HTTP îl cheamă în paralel
        self._lock = threading.RLock()

    def create(self, kind: JobKind, *, track_id: str | None, target_id: str | None, payload: BaseModel | None,
               depends_on: list[str] | None = None, step: str = "În coadă", defer: bool = False) -> Job:
        """Înregistrează job-ul și îl pune în coadă. Cu defer=True, îl pune în coadă mai târziu, cu enqueue()."""
        t = now()
        job = Job(id=new_id("job"), kind=kind, status=JobStatus.queued, step=step, progress=0,
                  track_id=track_id, target_id=target_id, created_at=t, updated_at=t)
        self.store.put("job", job)
        report(self.redis, job.id, status=JobStatus.queued, progress=0, step=step)
        if not defer and payload is not None:
            self.enqueue(job, payload, depends_on or [])
        return job

    def enqueue(self, job: Job, payload: BaseModel, depends_on: list[str]) -> None:
        self._enqueue(JobKind(job.kind), job.id, payload.model_dump(mode="json"), depends_on)

    def fail(self, job: Job, message: str) -> None:
        report(self.redis, job.id, status=JobStatus.failed, progress=0, error=message)
        self.sync(job.id)

    def latest(self, track_id: str, kind: JobKind) -> Job | None:
        jobs = [j for j in self.store.list("job", Job, track_id=track_id) if j.kind == kind and j.status != JobStatus.failed]
        return max(jobs, key=lambda j: j.created_at) if jobs else None

    def sync(self, job_id: str) -> Job | None:
        """Citește starea din Redis, o salvează și aplică rezultatul, o singură dată."""
        with self._lock:
            job = self.store.get("job", job_id, Job)
            if job is None:
                return None
            state = parse_state(self.redis.hgetall(job_key(job_id)))
            if not state:
                if job.status in FINISHED:
                    return job
                # starea se scrie la crearea job-ului; dacă lipsește, Redis a pierdut-o
                job = job.model_copy(update={"status": JobStatus.failed, "error": LOST, "updated_at": now()})
                self._update_target(job)
                self.store.put("job", job)
                self._fail_dependents(job)
                return job
            new = {"status": state.get("status", job.status), "progress": state.get("progress", job.progress),
                   "step": state.get("step"), "error": state.get("error")}
            changed = any(getattr(job, k) != v for k, v in new.items())
            just_failed = job.status != JobStatus.failed and new["status"] == JobStatus.failed
            if changed:
                job = job.model_copy(update={**new, "updated_at": now()})
            self._update_target(job)
            if just_failed:
                self._fail_dependents(job)
            if state.get("result") and state.get("applied") != "1":
                self._apply(JobResult.model_validate(state["result"]), job)
                self.redis.hset(job_key(job_id), "applied", "1")
            if changed:
                self.store.put("job", job)
            return job

    def sync_unfinished(self) -> int:
        """Aduce la zi job-urile neterminate: rezultatele trimise cât API-ul era oprit nu se pierd."""
        pending = [j for j in self.store.list("job", Job) if j.status not in FINISHED]
        for j in pending:
            self.sync(j.id)
        return len(pending)

    # ----------------------------------------------------------------------- interne

    def _apply(self, result: JobResult, job: Job | None = None) -> None:
        """Salvează rezultatul. Peste o entitate existentă, ia de la worker doar câmpurile pe care le calculează el.

        Worker-ul primește entitatea când intră în coadă. Între timp, utilizatorul sau alt job o poate schimba:
        separarea nu trebuie să șteargă tempo-ul găsit de analiză, iar un clip randat nu trebuie să șteargă
        hook-ul editat între timp.
        """
        model = RESULT_MODELS[result.kind]
        items = result.data if isinstance(result.data, list) else [result.data]
        fields = WORKER_FIELDS.get(result.kind)
        for item in items:
            obj = model.model_validate(item)
            existing = self.store.get(result.kind, obj.id, model)
            if existing is not None:
                if fields is not None:  # un câmp lăsat gol de worker nu șterge valoarea existentă
                    obj = existing.model_copy(update=obj.model_dump(include=fields, exclude_none=True))
                elif result.kind == "radar":  # ce a decis omul (revendicat, partener) rămâne
                    obj = obj.model_copy(update={"status": existing.status})
            self.store.put(result.kind, obj)
        if result.kind == "radar" and job is not None and job.kind == JobKind.radar_scan and job.track_id:
            self._drop_stale_radar(job.track_id, {model.model_validate(i).id for i in items})

    def _drop_stale_radar(self, track_id: str, found: set[str]) -> None:
        """Scanarea nouă e lista la zi: ce nu mai găsește (de pildă scos după sunet) iese din listă.

        Rămân videourile la care omul a hotărât ceva (revendicat, partener, ignorat).
        """
        for old in self.store.list("radar", RadarVideo, track_id=track_id):
            if old.id not in found and old.status == RadarStatus.new:
                self.store.delete("radar", old.id)

    def _update_target(self, job: Job) -> None:
        """Ține starea variantei sau a clipului în pas cu job-ul care lucrează la ea."""
        tid = job.target_id or ""
        kind, model = ("variant", Variant) if tid.startswith("var_") else ("clip", Clip) if tid.startswith("clp_") else (None, None)
        if not kind:
            return
        obj = self.store.get(kind, tid, model)
        if obj is None:
            return
        if job.status == JobStatus.running and obj.status == ProcessStatus.queued:
            self.store.put(kind, obj.model_copy(update={"status": ProcessStatus.processing}))
        elif job.status == JobStatus.failed and obj.status != ProcessStatus.failed:
            self.store.put(kind, obj.model_copy(update={"status": ProcessStatus.failed}))


    def _fail_dependents(self, job: Job) -> None:
        """RQ nu mai pornește job-urile care așteptau un job eșuat. Le marcăm eșuate, ca interfața să nu aștepte la nesfârșit.

        Separarea eșuată oprește variantele piesei care stau în coadă; o variantă eșuată oprește clipurile ei.
        """
        if job.track_id is None or job.kind not in (JobKind.separate, JobKind.variant, JobKind.mashup):
            return
        waiting = [j for j in self.store.list("job", Job, track_id=job.track_id) if j.status == JobStatus.queued and j.id != job.id]
        if job.kind == JobKind.separate:
            blocked = [j for j in waiting if j.kind in (JobKind.variant, JobKind.mashup)]
            why = "Separarea pistelor a eșuat, deci varianta nu s-a mai randat. Pornește din nou variantele."
        else:
            clip_ids = {c.id for c in self.store.list("clip", Clip, track_id=job.track_id) if c.variant_id == job.target_id}
            blocked = [j for j in waiting if j.kind == JobKind.clip and j.target_id in clip_ids]
            why = "Varianta a eșuat, deci clipul nu s-a mai randat. Pornește din nou varianta."
        for j in blocked:
            report(self.redis, j.id, status=JobStatus.failed, progress=0, error=why)
            self.sync(j.id)


def event_json(job: Job) -> str:
    return json.dumps({"job_id": job.id, "status": job.status, "step": job.step, "progress": job.progress, "error": job.error},
                      ensure_ascii=False)
