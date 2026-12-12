"""Worker simulat: ia job-urile din cozile Multivers și le termină cu rezultate de test.

La ce folosește:
- interfața vede tot drumul (încărcare → variante → clipuri → aprobare → pachet)
  înainte să fie gata worker-ele reale;
- plan B la demo, dacă un worker real cade.

Ce face, pe scurt:
- analiza: durata reală din WAV, tempo și tonalitate de test;
- variantele: sped up și slowed se aud diferit (schimbă viteza de redare a WAV-ului);
  restul sunt copii ale masterului;
- clipurile: cu ffmpeg, un clip 9:16 cu hook-ul și sunetul variantei; fără ffmpeg,
  un clip de rezervă „Clip simulat”, fără sunet;
- pachetul de lansare: un ZIP adevărat, cu manifestul, semnătura, audio și clipuri;
- radarul: videourile de test din packages/contracts/mocks/radar.json.

Rulare, din rădăcina repo-ului, cu .venv-ul API-ului:
    python scripts/worker_demo.py                      # toate cozile
    python scripts/worker_demo.py --cozi video,radar   # doar ce nu e gata încă
Pe Windows: dublu-click pe scripts\\windows\\worker-demo.cmd.

Nu rula în același timp un worker real pe aceeași coadă: și-ar împărți job-urile.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import io
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import types
import wave
import zipfile
from array import array
from datetime import datetime, timezone
from pathlib import Path

from multivers_contracts import (
    AnalyzeJob,
    ClipJob,
    JobResult,
    MashupJob,
    RadarScanJob,
    RadarVideo,
    ReleaseExportJob,
    SeparateJob,
    VariantJob,
    manifest_bytes,
    report,
    stem_keys,
)
from multivers_contracts.storage import bucket_name, get_bytes, make_client, put_bytes, repo_root

log = logging.getLogger("worker_demo")

COZI = ("gpu", "audio", "video", "radar")
TONALITATI = ["La minor", "Do major", "Re minor", "Fa major", "Mi minor", "Sol major", "Si minor", "Fa minor"]

# setate în main()
R = None  # redis.Redis
STORE = None
BUCKET = "multivers"
PAUZA = 0.8


# --------------------------------------------------------------------------- utilitare


def _load_env() -> None:
    """Citește .env din rădăcina repo-ului, fără să suprascrie variabilele deja setate."""
    path = repo_root() / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _pas(job_id: str, progress: int, step: str) -> None:
    report(R, job_id, status="running", progress=progress, step=step)
    time.sleep(PAUZA)


def _semn(text: str, mod: int) -> int:
    """Un număr stabil din text, ca rezultatele de test să nu se schimbe la fiecare rulare."""
    return int(hashlib.sha1(text.encode()).hexdigest()[:8], 16) % mod


def _citeste(key: str) -> bytes | None:
    try:
        return get_bytes(STORE, BUCKET, key)
    except Exception:
        return None


def _scrie(key: str, data: bytes, content_type: str) -> None:
    put_bytes(STORE, BUCKET, key, data, content_type)


def job(fn):
    """Raportează pornirea și eroarea. Excepția merge mai departe, ca RQ să nu ruleze job-urile dependente."""

    @functools.wraps(fn)
    def wrapper(job_id: str, payload: dict) -> None:
        print(f"> {fn.__name__} · {job_id}", flush=True)
        report(R, job_id, status="running", progress=2, step="Pornesc")
        try:
            fn(job_id, payload)
        except Exception as exc:
            log.exception("job %s", job_id)
            report(R, job_id, status="failed", progress=0,
                   error=f"Worker-ul simulat a eșuat: {exc}. Detaliile sunt în fereastra lui.")
            raise
        print(f"  gata · {job_id}", flush=True)

    return wrapper


# --------------------------------------------------------------------------- audio


def wav_sintetic(secunde: float = 30.0, rata: int = 22050) -> bytes:
    """Un WAV scurt, cu acorduri simple, pentru piesele demo care nu au master încărcat."""
    acorduri = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    n = int(secunde * rata)
    pe_acord = rata * 2
    probe = array("h")
    for i in range(n):
        f = acorduri[(i // pe_acord) % len(acorduri)]
        t = i / rata
        anvelopa = min(1.0, (i % pe_acord) / 2000) * (1 - (i % pe_acord) / pe_acord * 0.6)
        v = sum(math.sin(2 * math.pi * fr * t) for fr in f) / 3
        probe.append(int(v * anvelopa * 12000))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rata)
        w.writeframes(probe.tobytes())
    return buf.getvalue()


def durata_wav(data: bytes) -> float | None:
    try:
        with wave.open(io.BytesIO(data)) as w:
            return w.getnframes() / w.getframerate()
    except Exception:
        return None


def schimba_viteza(data: bytes, factor: float) -> tuple[bytes, float | None]:
    """Schimbă viteza de redare (și înălțimea), rescriind rata din antetul WAV. Fără WAV, întoarce datele neschimbate."""
    if abs(factor - 1) < 1e-6:
        return data, durata_wav(data)
    try:
        with wave.open(io.BytesIO(data)) as r:
            params = r.getparams()
            frames = r.readframes(r.getnframes())
        rata = max(4000, int(round(params.framerate * factor)))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(params.nchannels)
            w.setsampwidth(params.sampwidth)
            w.setframerate(rata)
            w.writeframes(frames)
        return buf.getvalue(), params.nframes / rata
    except Exception:
        return data, None


def master_sau_sintetic(track) -> tuple[bytes, bool]:
    """Masterul piesei. Dacă lipsește (piesele demo), scrie unul sintetic, ca restul drumului să meargă."""
    data = _citeste(track.master_key)
    if data is not None:
        return data, False
    data = wav_sintetic()
    if track.master_key.endswith(".wav"):
        _scrie(track.master_key, data, "audio/wav")
    return data, True


# --------------------------------------------------------------------------- multivers_audio.worker


@job
def analyze(job_id: str, payload: dict) -> None:
    j = AnalyzeJob.model_validate(payload)
    _pas(job_id, 15, "Citesc masterul")
    data, sintetic = master_sau_sintetic(j.track)
    _pas(job_id, 45, "Analiză: tempo")
    _pas(job_id, 75, "Analiză: tonalitate")
    durata = None if sintetic else durata_wav(data)
    track = j.track.model_copy(update={
        "bpm": j.track.bpm or float(90 + _semn(j.track.id, 70)),
        "key": j.track.key or TONALITATI[_semn(j.track.id + "k", len(TONALITATI))],
        "duration_sec": round(durata, 2) if durata else (j.track.duration_sec or 30.0),
    })
    report(R, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="track", data=track.model_dump(mode="json")))


@job
def separate(job_id: str, payload: dict) -> None:
    j = SeparateJob.model_validate(payload)
    _pas(job_id, 10, "Citesc masterul")
    data, _ = master_sau_sintetic(j.track)
    _pas(job_id, 35, "Separare piste: voce")
    _pas(job_id, 65, "Separare piste: instrumental")
    for key in stem_keys(j.track.id).values():
        _scrie(key, data, "audio/wav")
    _pas(job_id, 90, "Salvez pistele")
    report(R, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="track", data=j.track.model_dump(mode="json")))


PASI_VARIANTA = {
    "sped_up": "Schimb tempo-ul",
    "slowed_reverb": "Încetinesc și adaug reverb",
    "bass_boost": "Întăresc basul",
    "acapella": "Păstrez vocea",
    "karaoke": "Păstrez instrumentalul",
}


@job
def render_variant(job_id: str, payload: dict) -> None:
    j = VariantJob.model_validate(payload)
    v = j.variant
    _pas(job_id, 10, "Citesc pistele")
    sursa = None
    if v.type == "acapella":
        sursa = _citeste(j.stems.get("vocals", ""))
    elif v.type == "karaoke":
        sursa = _citeste(j.stems.get("instrumental", ""))
    if sursa is None:
        sursa, _ = master_sau_sintetic(j.track)
    _pas(job_id, 40, PASI_VARIANTA.get(v.type, "Randez varianta"))
    factor = 1 + v.params.tempo_pct / 100 if v.type in ("sped_up", "slowed_reverb") else 1.0
    audio, durata = schimba_viteza(sursa, factor)
    _pas(job_id, 75, "Mastering la −14 LUFS")
    key = v.audio_key or f"tracks/{v.track_id}/variants/{v.type}.wav"
    _scrie(key, audio, "audio/wav")
    if durata is None and j.track.duration_sec:
        durata = j.track.duration_sec / factor
    gata = v.model_copy(update={
        "status": "ready", "audio_key": key, "lufs": -14.0,
        "bpm": round((j.track.bpm or 120.0) * factor, 1),
        "duration_sec": round(durata, 2) if durata else None,
    })
    report(R, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="variant", data=gata.model_dump(mode="json")))


@job
def render_mashup(job_id: str, payload: dict) -> None:
    j = MashupJob.model_validate(payload)
    _pas(job_id, 15, "Citesc cele două piese")
    data, _ = master_sau_sintetic(j.track_a)
    _pas(job_id, 45, "Aliniez tempo-ul și tonalitatea")
    _pas(job_id, 75, "Mixez tranziția")
    key = j.variant.audio_key or f"tracks/{j.track_a.id}/variants/mashup.wav"
    _scrie(key, data, "audio/wav")
    durata = durata_wav(data)
    gata = j.variant.model_copy(update={
        "status": "ready", "audio_key": key, "lufs": -14.0, "bpm": j.track_a.bpm,
        "duration_sec": round(durata, 2) if durata else j.track_a.duration_sec,
    })
    report(R, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="variant", data=gata.model_dump(mode="json")))


# --------------------------------------------------------------------------- multivers_render.worker

FONTURI = [
    "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def _font() -> str | None:
    return next((f for f in FONTURI if Path(f).is_file()), None)


def clip_cu_ffmpeg(audio: bytes | None, hook: str, cta: str, start: float, durata: float) -> tuple[bytes, bytes] | None:
    """Clip 9:16 cu hook-ul pe ecran și sunetul variantei. None dacă ffmpeg sau fontul lipsesc."""
    ffmpeg, font = shutil.which("ffmpeg"), _font()
    if not ffmpeg or not font:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        shutil.copy(font, d / "font.ttf")  # căi relative: fără „C:” în filtrul ffmpeg
        (d / "hook.txt").write_text("\n".join(textwrap.wrap(hook, 18)) or " ", encoding="utf-8")
        (d / "cta.txt").write_text("\n".join(textwrap.wrap(cta, 34)) or " ", encoding="utf-8")
        filtru = ("drawtext=fontfile=font.ttf:textfile=hook.txt:fontcolor=0xEDEDEB:fontsize=76:line_spacing=16"
                  ":x=(w-text_w)/2:y=(h-text_h)/2-120,"
                  "drawtext=fontfile=font.ttf:textfile=cta.txt:fontcolor=0x8F949B:fontsize=44:line_spacing=12"
                  ":x=(w-text_w)/2:y=h-420")
        cmd = [ffmpeg, "-loglevel", "error", "-y", "-f", "lavfi",
               "-i", f"color=c=0x0E0F11:s=1080x1920:r=30:d={durata}"]
        if audio:
            (d / "audio.wav").write_bytes(audio)
            cmd += ["-ss", f"{start}", "-t", f"{durata}", "-i", "audio.wav"]
        cmd += ["-vf", filtru, "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "26",
                "-pix_fmt", "yuv420p"]
        cmd += (["-c:a", "aac", "-b:a", "160k", "-shortest"] if audio else ["-an"])
        cmd += ["-movflags", "+faststart", "clip.mp4"]
        try:
            subprocess.run(cmd, cwd=d, check=True, timeout=180, capture_output=True)
            subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-ss", "1", "-i", "clip.mp4", "-frames:v", "1",
                            "-vf", "scale=540:-2", "-q:v", "4", "thumb.jpg"], cwd=d, check=True, timeout=60,
                           capture_output=True)
            return (d / "clip.mp4").read_bytes(), (d / "thumb.jpg").read_bytes()
        except Exception as exc:
            log.warning("ffmpeg n-a mers (%s); folosesc clipul de rezervă.", exc)
            return None


@job
def render_clip(job_id: str, payload: dict) -> None:
    j = ClipJob.model_validate(payload)
    c = j.clip
    _pas(job_id, 10, "Aleg fragmentul")
    audio = _citeste(j.variant.audio_key) if j.variant.audio_key else None
    durata_v = durata_wav(audio) if audio else j.variant.duration_sec
    start = 0.0
    if durata_v and durata_v > c.duration_sec * 2:
        start = round(min(durata_v * 0.3, durata_v - c.duration_sec), 1)
    hook = next((h.text for h in c.hooks if h.lang == "ro"), c.hooks[0].text if c.hooks else "")
    _pas(job_id, 35, "Randez clipul 9:16")
    media = clip_cu_ffmpeg(audio, hook, c.caption_cta, start, c.duration_sec)
    if media is None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from demo_media import CLIP_MP4, THUMB_JPG

        media = (CLIP_MP4, THUMB_JPG)
    _pas(job_id, 85, "Salvez clipul și miniatura")
    video_key = c.video_key or f"tracks/{c.track_id}/clips/{c.id}.mp4"
    thumb_key = c.thumb_key or f"tracks/{c.track_id}/clips/{c.id}.jpg"
    _scrie(video_key, media[0], "video/mp4")
    _scrie(thumb_key, media[1], "image/jpeg")
    gata = c.model_copy(update={"status": "ready", "start_sec": start, "video_key": video_key, "thumb_key": thumb_key})
    report(R, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="clip", data=gata.model_dump(mode="json")))


def _nume_fisier(text: str) -> str:
    return re.sub(r"[^\w\- .()+]", "", text, flags=re.UNICODE).strip() or "fisier"


@job
def export_release(job_id: str, payload: dict) -> None:
    j = ReleaseExportJob.model_validate(payload)
    rel = j.release
    _pas(job_id, 10, "Pregătesc pachetul")
    variante = {v.id: v for v in j.variants}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", manifest_bytes(rel))
        if rel.manifest_signature:
            z.writestr("manifest.sig", rel.manifest_signature)  # ML-DSA-65, base64
        _pas(job_id, 40, "Adaug variantele audio")
        for item in rel.items:
            v = variante.get(item.variant_id)
            data = _citeste(v.audio_key) if v and v.audio_key else None
            if data:
                z.writestr(f"audio/{_nume_fisier(item.title_at_distributor)}.wav", data)
        _pas(job_id, 70, "Adaug clipurile")
        for c in j.clips:
            data = _citeste(c.video_key) if c.video_key else None
            if data:
                z.writestr(f"clipuri/{c.id}.mp4", data)
    key = rel.package_key or f"tracks/{rel.track_id}/release/{rel.id}.zip"
    _scrie(key, buf.getvalue(), "application/zip")
    gata = rel.model_copy(update={"package_key": key})
    report(R, job_id, status="done", progress=100, step="Gata",
           result=JobResult(kind="release", data=gata.model_dump(mode="json")))


# --------------------------------------------------------------------------- multivers_radar.worker


def videouri_radar(track) -> list[RadarVideo]:
    mocks = json.loads((repo_root() / "packages/contracts/mocks/radar.json").read_text(encoding="utf-8"))
    acum = datetime.now(timezone.utc)
    out = []
    for m in mocks:
        if m["track_id"] == track.id:  # piesa demo: rezultatele salvate, cu stările lor
            out.append(RadarVideo.model_validate(m))
            continue
        titlu_demo = "Noapte pe A2"
        out.append(RadarVideo.model_validate({
            **m,
            "id": f"rdr_{hashlib.sha1((track.id + m['youtube_id']).encode()).hexdigest()[:10]}",
            "track_id": track.id,
            "title": m["title"].replace(titlu_demo, track.title),
            "views": int(m["views"] * (0.4 + _semn(track.id + m["youtube_id"], 100) / 100)),
            "found_at": acum.isoformat(),
            "status": "new",
        }))
    return out


@job
def scan(job_id: str, payload: dict) -> None:
    j = RadarScanJob.model_validate(payload)
    _pas(job_id, 15, "Caut pe YouTube")
    _pas(job_id, 45, "Descarc fragmente audio")
    _pas(job_id, 75, "Compar amprentele (Chromaprint)")
    videos = videouri_radar(j.track)
    report(R, job_id, status="done", progress=100, step=f"Gata: {len(videos)} variante neoficiale",
           result=JobResult(kind="radar", data=[v.model_dump(mode="json") for v in videos]))


# --------------------------------------------------------------------------- pornire


def inregistreaza_module() -> None:
    """Pune funcțiile de mai sus sub numele din JOB_FUNCTIONS, ca RQ să le găsească în acest proces."""
    module = {
        "multivers_audio": {"analyze": analyze, "separate": separate, "render_variant": render_variant,
                            "render_mashup": render_mashup},
        "multivers_render": {"render_clip": render_clip, "export_release": export_release},
        "multivers_radar": {"scan": scan},
    }
    for pachet, functii in module.items():
        parinte = types.ModuleType(pachet)
        parinte.__path__ = []  # type: ignore[attr-defined]
        copil = types.ModuleType(f"{pachet}.worker")
        copil.__dict__.update(functii)
        parinte.worker = copil  # type: ignore[attr-defined]
        sys.modules[pachet] = parinte
        sys.modules[f"{pachet}.worker"] = copil


def main(argv: list[str] | None = None) -> None:
    global R, STORE, BUCKET, PAUZA
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Worker simulat pentru Multivers.")
    p.add_argument("--cozi", default=",".join(COZI), help="Cozile ascultate, cu virgulă. Implicit: toate.")
    p.add_argument("--pauza", type=float, default=0.8, help="Secunde între pașii unui job. Implicit 0,8.")
    p.add_argument("--burst", action="store_true", help="Se oprește când cozile sunt goale (pentru teste).")
    args = p.parse_args(argv)

    _load_env()
    import redis
    from rq import Queue, SimpleWorker

    cozi = [c.strip() for c in args.cozi.split(",") if c.strip()]
    necunoscute = [c for c in cozi if c not in COZI]
    if necunoscute:
        p.error(f"Cozi necunoscute: {', '.join(necunoscute)}. Există: {', '.join(COZI)}.")
    PAUZA = max(0.0, args.pauza)
    url = os.environ.get("REDIS_URL") or "redis://127.0.0.1:6379/0"
    R = redis.Redis.from_url(url.replace("//localhost", "//127.0.0.1"))
    STORE, BUCKET = make_client(), bucket_name()
    try:
        STORE.make_bucket(BUCKET)
    except Exception:
        pass
    inregistreaza_module()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    print(f"Worker simulat pe cozile: {', '.join(cozi)}. Stocare: {getattr(STORE, 'root', 's3')}", flush=True)
    print("Oprește-l cu Ctrl+C.", flush=True)
    worker = SimpleWorker([Queue(c, connection=R) for c in cozi], connection=R)
    worker.work(burst=args.burst, logging_level="WARNING")


if __name__ == "__main__":
    main()
