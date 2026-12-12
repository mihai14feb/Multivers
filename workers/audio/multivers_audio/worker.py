"""Job-urile cozilor `audio` și `gpu`: analiză, separarea pistelor, variante și mashup.

Fiecare funcție publică e pornită de RQ cu (job_id, payload), ca în `packages/contracts` (JOB_FUNCTIONS).
Munca propriu-zisă e în funcțiile `run_*`, care primesc Redis și stocarea, ca să poată fi testate fără servere.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import os
import re
import time

import numpy as np
from multivers_contracts import AnalyzeJob, JobResult, MashupJob, SeparateJob, VariantJob, report, stem_keys
from multivers_contracts.storage import bucket_name, get_bytes, make_client, put_bytes

from . import SR, AudioError
from . import analyze as analysis
from . import mashup as mashups
from . import separate as separation
from . import variants
from .audio_io import decode, duration_sec, encode_wav
from .master import master

log = logging.getLogger("multivers_audio.worker")

VARIANT_STEPS = {
    "sped_up": "Schimb tempo-ul",
    "slowed_reverb": "Încetinesc și adaug reverb",
    "bass_boost": "Întăresc basul",
    "acapella": "Păstrez vocea",
    "karaoke": "Păstrez instrumentalul",
}
WHAT = {"master": "Fișierul master", "vocals": "Pista de voce", "instrumental": "Pista instrumentală"}


class Ctx:
    """Redis, stocarea și raportarea progresului pentru un job."""

    def __init__(self, job_id: str, redis, store, bucket: str) -> None:
        self.job_id, self.redis, self.store, self.bucket = job_id, redis, store, bucket

    def step(self, progress: int, text: str) -> None:
        report(self.redis, self.job_id, status="running", progress=progress, step=text)

    def done(self, kind: str, model) -> None:
        report(self.redis, self.job_id, status="done", progress=100, step="Gata",
               result=JobResult(kind=kind, data=model.model_dump(mode="json")))

    def read(self, key: str | None, what: str) -> bytes:
        try:
            return get_bytes(self.store, self.bucket, key or "")
        except Exception as exc:
            again = "Încarcă din nou piesa." if what == WHAT["master"] else "Pornește din nou generarea variantelor."
            raise AudioError(f"{what} lipsește din stocare. {again}") from exc

    def find(self, key: str) -> bytes | None:
        try:
            return get_bytes(self.store, self.bucket, key)
        except Exception:
            return None

    def write(self, key: str, data: bytes) -> None:
        put_bytes(self.store, self.bucket, key, data, "audio/wav")

    def audio(self, key: str | None, name: str) -> np.ndarray:
        return decode(self.read(key, WHAT[name]))


# --------------------------------------------------------------------------- analiza


def run_analyze(ctx: Ctx, job: AnalyzeJob) -> None:
    ctx.step(10, "Citesc masterul")
    audio = ctx.audio(job.track.master_key, "master")
    ctx.step(40, "Analiză: tempo")
    bpm = analysis.tempo(audio)
    ctx.step(70, "Analiză: tonalitate")
    key = analysis.key(audio)
    ctx.done("track", job.track.model_copy(update={
        "bpm": bpm if bpm is not None else job.track.bpm,
        "key": key if key is not None else job.track.key,
        "duration_sec": round(duration_sec(audio), 2),
    }))


# --------------------------------------------------------------------------- separarea


def cache_keys(digest: str, engine: str) -> dict[str, str]:
    """Unde ținem pistele unui master deja separat, ca aceeași piesă să nu treacă de două ori prin model."""
    slug = re.sub(r"[^a-z0-9]+", "-", engine.lower()).strip("-")
    return {name: f"cache/stems/{digest[:32]}/{slug}/{name}.wav" for name in ("vocals", "instrumental")}


def cache_enabled() -> bool:
    return os.environ.get("MULTIVERS_SEPARARE_CACHE", "1").strip().lower() not in ("0", "nu", "false", "off")


class Throttle:
    """Lasă să treacă un raport de progres doar dacă a crescut vizibil sau a trecut o jumătate de secundă."""

    def __init__(self, ctx: Ctx, text: str, low: int, high: int) -> None:
        self.ctx, self.text, self.low, self.high = ctx, text, low, high
        self.last, self.at = low, 0.0

    def __call__(self, fraction: float) -> None:
        value = self.low + int(round((self.high - self.low) * min(1.0, max(0.0, fraction))))
        now = time.monotonic()
        if value > self.last and (value - self.last >= 3 or now - self.at >= 0.5 or value >= self.high):
            self.last, self.at = value, now
            self.ctx.step(value, self.text)


def run_separate(ctx: Ctx, job: SeparateJob) -> None:
    ctx.step(5, "Citesc masterul")
    data = ctx.read(job.track.master_key, WHAT["master"])
    keys = stem_keys(job.track.id)
    ctx.step(8, "Pregătesc modelul de separare")
    engine = separation.engine()
    name = engine.name if engine else "simplu"
    label = engine.label if engine else "fără model"
    cached = cache_keys(hashlib.sha256(data).hexdigest(), engine.model if engine else "simplu")
    if cache_enabled():
        found = {stem: ctx.find(key) for stem, key in cached.items()}
        if all(found.values()):
            ctx.step(90, "Pistele acestei piese erau deja separate")
            for stem, key in keys.items():
                ctx.write(key, found[stem])
            return ctx.done("track", job.track)
    audio = decode(data)
    text = f"Separare piste · {label}"
    ctx.step(12, text)
    stems = separation.separate(audio, Throttle(ctx, text, 12, 86))
    log.info("Separare %s: %.1f s pentru %.1f s de muzică (motor: %s).", job.track.id, stems.seconds,
             duration_sec(audio), stems.engine)
    ctx.step(88, "Salvez pistele")
    for stem, wav in (("vocals", stems.vocals), ("instrumental", stems.instrumental)):
        encoded = encode_wav(wav, "FLOAT")
        ctx.write(keys[stem], encoded)
        if cache_enabled() and stems.engine == name:  # nu păstrăm rezultatul unui motor de rezervă sub numele celui bun
            ctx.write(cached[stem], encoded)
    ctx.done("track", job.track)


# --------------------------------------------------------------------------- variantele


def run_variant(ctx: Ctx, job: VariantJob) -> None:
    variant = job.variant
    ctx.step(10, "Citesc pistele")
    name = variants.source_for(variant.type)
    source = ctx.audio(job.track.master_key if name == "master" else job.stems.get(name), name)
    ctx.step(40, VARIANT_STEPS.get(variant.type, "Randez varianta"))
    params = variant.params
    shaped = variants.apply_params(source, params.tempo_pct, params.pitch_st, params.bass_db, params.reverb_mix_pct)
    ctx.step(75, "Mastering la −14 LUFS")
    audio, lufs = master(shaped)
    ctx.step(90, "Salvez varianta")
    key = variant.audio_key or f"tracks/{variant.track_id}/variants/{variant.type}.wav"
    ctx.write(key, encode_wav(audio))
    bpm = round(job.track.bpm * (1 + params.tempo_pct / 100), 1) if job.track.bpm else None
    ctx.done("variant", variant.model_copy(update={
        "status": "ready", "audio_key": key, "lufs": lufs, "bpm": bpm, "duration_sec": round(duration_sec(audio), 2),
    }))


# --------------------------------------------------------------------------- mashup-ul


def _tempo_and_key(ctx: Ctx, track, loaded: dict[str, np.ndarray]) -> tuple[float, str | None]:
    """Tempo-ul și tonalitatea din analiză; dacă analiza nu le-a aflat încă, le măsurăm acum pe master."""
    if track.bpm and track.key:
        return track.bpm, track.key
    full = loaded["master"] if "master" in loaded else ctx.audio(track.master_key, "master")
    bpm = track.bpm or analysis.tempo(full)
    if not bpm:
        raise AudioError(f"Nu am găsit un ritm clar în „{track.title}”. Mashup-ul are nevoie de o piesă cu tempo constant.")
    return bpm, track.key or analysis.key(full)


def _load(ctx: Ctx, track, names: tuple[str, ...]) -> dict[str, np.ndarray]:
    keys = {"master": track.master_key, **stem_keys(track.id)}
    return {name: ctx.audio(keys[name], name) for name in names}


def run_mashup(ctx: Ctx, job: MashupJob) -> None:
    request, mode = job.request, str(job.request.mode)
    needs = mashups.needs(mode)
    ctx.step(10, "Citesc cele două piese")
    a, b = _load(ctx, job.track_a, needs["a"]), _load(ctx, job.track_b, needs["b"])
    bpm_a, key_a = _tempo_and_key(ctx, job.track_a, a)
    bpm_b, key_b = _tempo_and_key(ctx, job.track_b, b)
    ctx.step(35, "Aliniez tempo-ul și tonalitatea")
    other = mashups.conform(b[needs["b"][0]], bpm_b, bpm_a, key_b, key_a)
    ctx.step(60, "Mixez tranziția")
    mixed = mashups.mix(mode, a, other, bpm_a, request.transition_bars, request.start_sec)
    ctx.step(80, "Mastering la −14 LUFS")
    audio, lufs = master(mixed)
    ctx.step(92, "Salvez mashup-ul")
    key = job.variant.audio_key or f"tracks/{job.track_a.id}/variants/mashup.wav"
    ctx.write(key, encode_wav(audio))
    ctx.done("variant", job.variant.model_copy(update={
        "status": "ready", "audio_key": key, "lufs": lufs, "bpm": round(bpm_a, 1),
        "duration_sec": round(duration_sec(audio), 2),
    }))


# --------------------------------------------------------------------------- intrările pentru RQ


_shared: dict[str, object] = {}


def _connect() -> tuple[object, object, str]:
    """Redis și stocarea, deschise o singură dată pe proces."""
    if not _shared:
        import redis as redis_lib

        url = os.environ.get("REDIS_URL") or "redis://127.0.0.1:6379/0"
        _shared["redis"] = redis_lib.Redis.from_url(url.replace("//localhost", "//127.0.0.1"))  # pe Windows, localhost întârzie
        _shared["store"], _shared["bucket"] = make_client(), bucket_name()
        try:
            _shared["store"].make_bucket(_shared["bucket"])
        except Exception:
            pass
    return _shared["redis"], _shared["store"], str(_shared["bucket"])


def _entry(model, run):
    """Învelește un `run_*`: validează datele, raportează pornirea și, la eroare, mesajul pentru interfață."""

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(job_id: str, payload: dict) -> None:
            redis, store, bucket = _connect()
            ctx = Ctx(job_id, redis, store, bucket)
            started = time.perf_counter()
            try:
                ctx.step(2, "Pornesc")
                run(ctx, model.model_validate(payload))
            except AudioError as exc:  # mesaj scris deja pentru om
                report(redis, job_id, status="failed", progress=0, error=str(exc))
                raise
            except Exception as exc:
                log.exception("job %s", job_id)
                report(redis, job_id, status="failed", progress=0,
                       error=f"Worker-ul audio s-a oprit: {exc}. Detaliile sunt în fereastra lui.")
                raise
            log.info("%s · %s · %.1f s", fn.__name__, job_id, time.perf_counter() - started)

        return wrapper

    return decorator


@_entry(AnalyzeJob, run_analyze)
def analyze(job_id: str, payload: dict) -> None: ...


@_entry(SeparateJob, run_separate)
def separate(job_id: str, payload: dict) -> None: ...


@_entry(VariantJob, run_variant)
def render_variant(job_id: str, payload: dict) -> None: ...


@_entry(MashupJob, run_mashup)
def render_mashup(job_id: str, payload: dict) -> None: ...
