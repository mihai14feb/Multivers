"""Worker-ul din coada `video`.

    rq worker video --url $REDIS_URL
    rq worker -w rq.worker.SimpleWorker video --url redis://127.0.0.1:6379/0    # pe Windows

Funcțiile au semnătura din contract: `def nume(job_id: str, payload: dict) -> None`.
"""

import io
import json
import os
import re
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from multivers_clips import MULTIVERS_CLIP, CropDecision, Stock, beat_times, best_start, cut_audio, cut_video, thumbnail, verify_export
from multivers_clips.cut import probe_duration
from multivers_contracts import ClipJob, ClipLicense, JobResult, ReleaseExportJob, manifest_bytes, report
from multivers_contracts.enums import ProcessStatus, TemplateStyle, VariantType, VideoSource
from multivers_contracts.storage import bucket_name, get_bytes, make_client, put_bytes, repo_root

from . import remotion

THUMB_AT_SEC = 1.0  # hook-ul e așezat, caption-ul e pe ecran
MIN_CLIP_SEC = 3.0
HOOK_LANG = "ro"  # hook-ul de pe video: româna dacă există, altfel primul din listă


def stock_dir() -> Path:
    """Unde stau filmările de rezervă descărcate (MULTIVERS_STOC_DIR, implicit data/stoc din repo)."""
    env = os.environ.get("MULTIVERS_STOC_DIR")
    return Path(env) if env else repo_root(Path(__file__).parent) / "data" / "stoc"


def follow_subject() -> bool:
    """Încadrarea pe artist (implicit). MULTIVERS_INCADRARE=mijloc o oprește: tăiere la mijloc, ca înainte."""
    return os.environ.get("MULTIVERS_INCADRARE", "artist").strip().lower() != "mijloc"


def make_stock() -> Stock:
    return Stock(stock_dir())


PLAN_VERSION = 1


def plan_key(track_id: str, clip_id: str) -> str:
    """Fișierul de lângă clip în care stau cadrul ales, ce a blocat omul și verificarea fișierului randat."""
    return f"tracks/{track_id}/clips/{clip_id}.plan.json"


def strict_verification() -> bool:
    """MULTIVERS_VERIFICARE=strict: un clip care pică verificarea nu se salvează. Implicit doar se notează."""
    return os.environ.get("MULTIVERS_VERIFICARE", "").strip().lower() == "strict"


def read_plan(store: Any, bucket: str, key: str) -> dict:
    """Planul salvat al clipului. Un plan lipsă, stricat sau cu altă versiune e ca și cum n-ar fi."""
    try:
        raw = _read_optional(store, bucket, key)
        data = json.loads(raw) if raw else {}
    except Exception:  # planul nu are voie să oprească un clip
        return {}
    return data if isinstance(data, dict) and data.get("schema_version") == PLAN_VERSION else {}


def locked_crop(plan: dict, footage_name: str) -> tuple[CropDecision | None, float | None]:
    """Cadrul blocat de om pentru filmarea aceasta: o hotărâre gata făcută sau doar centrul cerut."""
    if not plan.get("locks", {}).get("crop") or plan.get("footage") not in (None, footage_name):
        return None, None
    if plan.get("manual_center") is not None:
        return None, float(plan["manual_center"])
    try:
        return (CropDecision.from_dict(plan["crop"]) if plan.get("crop") else None), None
    except (KeyError, TypeError, ValueError):
        return None, None


def frame_footage(src: Path, dst: Path, duration: float, plan: dict, footage_name: str) -> CropDecision:
    """Taie filmarea la 9:16 cu un singur cadru fix: cel blocat de om, altfel cel ales pe dovezi."""
    decision, center = locked_crop(plan, footage_name)
    if decision is not None and decision.geometry.src_w and decision.status:
        from multivers_clips.cut import probe_size
        if (decision.geometry.src_w, decision.geometry.src_h) != probe_size(src):
            decision = None  # altă filmare cu același nume: cadrul vechi nu mai e valabil
    return cut_video(src, dst, duration, follow_subject=follow_subject(), decision=decision, manual_center=center)

# „Înainte / după”: cât din clip e originalul și cum se numește fiecare variantă pe ecran.
BEFORE_SHARE, BEFORE_MAX_SEC = 0.35, 5.0
BEFORE_LABEL = "original"
VARIANT_LABELS = {
    VariantType.sped_up: "sped up",
    VariantType.slowed_reverb: "slowed + reverb",
    VariantType.bass_boost: "bass boost",
    VariantType.acapella: "acapella",
    VariantType.karaoke: "karaoke",
    VariantType.mashup: "mashup",
}
TEMPO_VARIANTS = (VariantType.sped_up, VariantType.slowed_reverb)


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


def before_split(duration: float) -> float:
    """Câte secunde din clipul „Înainte / după” sunt originalul."""
    return round(min(BEFORE_MAX_SEC, duration * BEFORE_SHARE), 2)


def original_position(variant, variant_sec: float) -> float:
    """Unde e în original momentul de la `variant_sec` din variantă (variantele cu tempo schimbat sunt mai lungi sau mai scurte)."""
    factor = 1 + variant.params.tempo_pct / 100 if variant.type in TEMPO_VARIANTS else 1.0
    return variant_sec * factor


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

        extra: dict = {}
        style = TemplateStyle(clip.template_style)
        master = _read_optional(store, bucket, job.track.master_key) if style == TemplateStyle.inainte_dupa else None
        if master is not None:
            # întâi câteva secunde din original, din același loc al piesei, apoi varianta
            split = before_split(duration)
            start = best_start(work / "varianta.wav", window_sec=duration - split)
            (work / "master").write_bytes(master)
            origin = max(0.0, min(original_position(variant, start), probe_duration(work / "master") - split))
            cut_audio(work / "master", work / "before.wav", origin, split, fade_sec=0.08)
            cut_audio(work / "varianta.wav", work / "audio.wav", start, duration - split)
            extra = {"beforeAudioUrl": "before.wav", "splitSec": split, "beforeLabel": BEFORE_LABEL,
                     "afterLabel": VARIANT_LABELS.get(variant.type, str(variant.type))}
        else:
            start = best_start(work / "varianta.wav", window_sec=duration)
            cut_audio(work / "varianta.wav", work / "audio.wav", start, duration)
        if style == TemplateStyle.versuri_pe_ecran:
            extra = {"beats": beat_times(work / "audio.wav")}

        video_name = ""
        stock_update: dict = {}
        plan = read_plan(store, bucket, plan_key(clip.track_id, clip.id))
        crop: CropDecision | None = None
        footage_name = ""
        key = footage_key(job.track.footage_keys, clip.source_file)
        footage = _read_optional(store, bucket, key) if key else None
        if footage is not None:
            report(redis, job_id, status="running", progress=14, step="Tai clipul la 9:16")
            source = work / f"sursa{Path(key).suffix or '.mp4'}"
            source.write_bytes(footage)
            crop = frame_footage(source, work / "video.mp4", duration, plan, clip.source_file or "")
            footage_name = clip.source_file or ""
            video_name = "video.mp4"
        elif clip.source == VideoSource.pexels:
            # clipul fără filmarea artistului: o filmare gratuită de pe Pixabay (Pexels nu mai dă chei noi)
            report(redis, job_id, status="running", progress=12, step="Caut o filmare de rezervă")
            pool = make_stock()
            # filmarea aleasă de om (clip.source_file = „pixabay_<id>_….mp4”) are prioritate
            stock = pool.by_source_file(clip.source_file)
            if stock is None:
                stock, _note = pool.find(str(variant.type), clip.id, min_sec=min(duration, 10.0))
            if stock is not None:
                report(redis, job_id, status="running", progress=14, step="Tai clipul la 9:16")
                crop = frame_footage(stock.path, work / "video.mp4", duration, plan, stock.file_name)
                footage_name = stock.file_name
                video_name = "video.mp4"
                stock_update = {"source_file": stock.file_name,
                                "license": ClipLicense(provider=stock.provider, author=stock.author, url=stock.url)}

        hook = pick_hook(clip.hooks)
        props = {"audioUrl": "audio.wav", "videoUrl": video_name, "hookText": hook.text,
                 "caption": clip.caption_cta, "durationSec": duration, "lang": str(hook.lang), **extra}
        if stock_update:
            license_ = stock_update["license"]
            props["credit"] = f"video: {license_.author} / {license_.provider.capitalize()}"

        def on_progress(pct: int) -> None:
            report(redis, job_id, status="running", progress=20 + round(pct * 0.7), step=f"Randez clipul · {pct} %")

        report(redis, job_id, status="running", progress=20, step="Pornesc randarea")
        output = work / "clip.mp4"
        remotion.render(remotion.composition_for(clip.template_style), props, work, output, on_progress)

        report(redis, job_id, status="running", progress=91, step="Verific clipul randat")
        checked = check_export(output, duration)
        if checked.get("status") == "FAILED" and strict_verification():
            names = ", ".join(c["name"] for c in checked.get("checks", []) if not c["ok"])
            raise JobError(f"Clipul randat nu a trecut verificarea ({names}). Randează din nou; dacă se repetă, spune-i lui Andrei.")

        report(redis, job_id, status="running", progress=93, step="Salvez clipul și miniatura")
        thumbnail(output, work / "thumb.jpg", at_sec=min(THUMB_AT_SEC, duration / 2))
        put_bytes(store, bucket, video_key, output.read_bytes(), "video/mp4")
        put_bytes(store, bucket, thumb_key, (work / "thumb.jpg").read_bytes(), "image/jpeg")
        save_plan(store, bucket, plan_key(clip.track_id, clip.id), plan, crop, footage_name, checked)

    # API-ul ia din rezultat doar câmpurile din WORKER_FIELDS (status, start_sec, video_key, thumb_key); restul rămâne
    # cum l-a editat omul. Pentru o filmare de rezervă trimitem și sursa și licența (C-VIDEO-2); le păstrează API-ul
    # doar după ce Mihai le adaugă în WORKER_FIELDS["clip"].
    return clip.model_copy(update={"status": ProcessStatus.ready, "start_sec": start, "video_key": video_key,
                                   "thumb_key": thumb_key, **stock_update})


def check_export(output: Path, duration: float) -> dict:
    """Verificarea fișierului randat (multivers_clips.verify). O eroare a verificării nu oprește clipul."""
    try:
        return verify_export(output, expected_sec=duration, profile=MULTIVERS_CLIP).to_dict()
    except Exception as err:
        return {"status": "REVIEW", "profile": MULTIVERS_CLIP.name, "checks": [], "error": type(err).__name__}


def save_plan(store: Any, bucket: str, key: str, old: dict, crop: CropDecision | None, footage_name: str, checked: dict) -> None:
    """Scrie lângă clip cadrul folosit, ce a blocat omul și verificarea. Dacă nu se poate scrie, clipul rămâne bun."""
    status = checked.get("status", "REVIEW")
    if status == "READY" and crop is not None and crop.needs_review:
        status = "REVIEW"
    plan = {"schema_version": PLAN_VERSION, "status": status, "footage": footage_name or None,
            "crop": crop.to_dict() if crop else None,
            "locks": {"crop": bool(old.get("locks", {}).get("crop"))}, "verification": checked}
    if old.get("manual_center") is not None and plan["locks"]["crop"]:
        plan["manual_center"] = old["manual_center"]
    try:
        put_bytes(store, bucket, key, json.dumps(plan, ensure_ascii=False).encode("utf-8"), "application/json")
    except Exception:
        pass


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
