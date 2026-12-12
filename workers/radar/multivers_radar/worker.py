from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from multivers_contracts import JobResult, RadarScanJob, RadarVideo, VariantType, report
from multivers_contracts.storage import repo_root

from .audio import Target, confirm, confirmed_by_audio, final_pct, other_recording
from .classify import Classifier
from .metadata import estimate_pct, reupload_groups, speed
from .search import QuotaExceeded, Searcher, YouTubeError

FIXTURES = Path(__file__).parent.parent / "fixtures"
MIN_PCT = 30.0


def radar_id(track_id: str, youtube_id: str) -> str:
    return "rdr_" + hashlib.sha256(f"{track_id}:{youtube_id}".encode()).hexdigest()[:16]


def norm(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", text.casefold()).split())


def load(path: Path) -> list[RadarVideo]:
    return [RadarVideo.model_validate(r) for r in json.loads(path.read_text(encoding="utf-8"))]


def saved(track, fixtures: Path = FIXTURES) -> list[RadarVideo] | None:
    path = fixtures / f"{track.id}.json"
    if path.exists():
        return load(path)
    title = norm(track.title)
    if not title:
        return None
    for path in sorted(fixtures.glob("*.json")):
        videos = load(path)
        if videos and sum(title in norm(v.title) for v in videos) * 2 >= len(videos):
            return [v.model_copy(update={"id": radar_id(track.id, v.youtube_id), "track_id": track.id}) for v in videos]
    return None


def own_channel(channel: str | None, artist: str) -> bool:
    """Canalul artistului („Minelli”, „Minelli - Topic”, „MinelliVEVO”) publică variante oficiale, nu neoficiale."""
    c, a = norm(channel or "").replace(" ", ""), norm(artist).replace(" ", "")
    return bool(a) and c in (a, f"{a}topic", f"{a}vevo")


VERDICTS_DIR = Path("data/radar/verdicte")
LISTENER_PCT = 90.0  # potrivirea unui video confirmat de al doilea ascultător


def load_verdicts(track_id: str) -> dict[str, dict]:
    """Verdictele celui de-al doilea ascultător pentru o piesă: {youtube_id: {"same": true|false|null, "type": …}}."""
    path = (VERDICTS_DIR if VERDICTS_DIR.is_absolute() else repo_root() / VERDICTS_DIR) / f"{track_id}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def verdict_type(verdict: dict | None, current):
    """Tipul spus de al doilea ascultător, când e unul din contract; „altceva” scoate videoul (None)."""
    if not verdict or verdict.get("same") is not True or not verdict.get("type"):
        return current
    if verdict["type"] == "altceva":
        return None
    try:
        return VariantType(verdict["type"])
    except ValueError:
        return current


MEMO_PATH = Path("data/radar/clasificari.json")


def _memo_file() -> Path:
    return MEMO_PATH if MEMO_PATH.is_absolute() else repo_root() / MEMO_PATH


def load_memo() -> dict[str, str]:
    try:
        return json.loads(_memo_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_memo(memo: dict[str, str]) -> None:
    path = _memo_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(memo, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def finish(redis, job_id: str, videos: list[RadarVideo], text: str) -> list[RadarVideo]:
    result = JobResult(kind="radar", data=[v.model_dump(mode="json") for v in videos])
    report(redis, job_id, status="done", progress=100, step=text, result=result)
    return videos


def run(
    job_id: str,
    job: RadarScanJob,
    redis,
    searcher: Searcher | None = None,
    classifier: Classifier | None = None,
    now: datetime | None = None,
    confirm_audio: bool = True,
) -> list[RadarVideo]:
    def step(progress: int, text: str) -> None:
        report(redis, job_id, status="running", progress=progress, step=text)

    track = job.track
    if searcher is None and not os.environ.get("YOUTUBE_API_KEY") and (demo := saved(track)) is not None:
        return finish(redis, job_id, demo, f"Gata: {len(demo)} variante neoficiale, din rezultatele salvate")
    step(5, "Caut variantele pe YouTube")
    try:
        searcher = searcher or Searcher()
        deep = getattr(searcher, "search_deep", None) if os.environ.get("MULTIVERS_RADAR_ADANC", "1") != "0" else None
        found = deep(track.title, track.artist) if deep else searcher.search_track(track.title)
    except (QuotaExceeded, YouTubeError):
        if (demo := saved(track)) is None:
            raise
        found = None
    if found is None or not (found.from_api or found.from_cache or getattr(found, "from_ytdlp", None)):
        if (demo := saved(track)) is not None:
            return finish(redis, job_id, demo, f"YouTube nu e disponibil; {len(demo)} variante din rezultatele salvate")
        if found is None:
            raise YouTubeError("YouTube nu e disponibil.")
    step(40, "Clasific variantele")
    classifier = classifier or Classifier()
    memo = load_memo() if classifier.client is not None else None
    types = classifier.classify(track.title, [(c.title, c.description) for c in found.candidates], memo=memo, artist=track.artist)
    if memo is not None:
        save_memo(memo)
    kept = [(c, t) for c, t in zip(found.candidates, types) if t is not None and not own_channel(c.channel, track.artist)]

    step(60, "Estimez potrivirea din titlu, durată și descriere")
    pct = {
        c.youtube_id: estimate_pct(
            t,
            c.title,
            c.description,
            c.tags,
            c.category_id,
            c.duration_sec,
            track.title,
            track.artist,
            track.duration_sec,
        )
        for c, t in kept
    }
    kept = [(c, t) for c, t in kept if pct[c.youtube_id] >= MIN_PCT]
    group = os.environ.get("MULTIVERS_RADAR_REURCARI", "toate") == "grupeaza"
    step(85, "Scot videourile reurcate" if group else "Păstrez fiecare încărcare, de pe fiecare canal")
    if group:
        # la cerere: dintr-un grup de reurcări (același tip, titlu și durată) rămâne doar cea mai văzută
        views = {c.youtube_id: c.views or 0 for c, _ in kept}
        groups = reupload_groups([(c.youtube_id, t, c.title, c.duration_sec) for c, t in kept])
        best = {max(g, key=lambda i: views[i]) for g in groups}
        kept = [(c, t) for c, t in kept if c.youtube_id in best]
    # Implicit rămân toate: fiecare încărcare e un video separat, pe alt canal, care strânge vizualizări în locul labelului.
    step(90, "Confirm după sunet")
    top = sorted(kept, key=lambda ct: pct[ct[0].youtube_id], reverse=True)
    targets = [Target(c.youtube_id, c.duration_sec, speed(c.duration_sec, track.duration_sec)) for c, _ in top]
    heard = confirm(targets, track.master_key, track_id=track.id) if confirm_audio else {}
    # Sunetul are ultimul cuvânt: confirmă (90-100 %), scade scorul celor care seamănă doar puțin și scoate
    # videourile care nu au nimic din piesă (altă înregistrare cu același titlu, de pildă un remix).
    pct = {i: final_pct(p, heard.get(i)) for i, p in pct.items()}
    # Al doilea ascultător (un model care aude audio) are ultimul cuvânt acolo unde s-a pronunțat:
    # „aceeași înregistrare” ține videoul și îl confirmă, „altă înregistrare” îl scoate.
    verdicts = load_verdicts(track.id)
    same = {i for i, v in verdicts.items() if v.get("same") is True}
    different = {i for i, v in verdicts.items() if v.get("same") is False}
    pct = {i: max(p, LISTENER_PCT) if i in same else p for i, p in pct.items()}
    kept = [(c, verdict_type(verdicts.get(c.youtube_id), t)) for c, t in kept]
    others = sum((other_recording(heard.get(c.youtube_id)) and c.youtube_id not in same) or c.youtube_id in different for c, _ in kept)
    kept = [(c, t) for c, t in kept if t is not None and c.youtube_id not in different
            and (c.youtube_id in same or (pct[c.youtube_id] >= MIN_PCT and not other_recording(heard.get(c.youtube_id))))]

    when = now or datetime.now(UTC)
    videos = [
        RadarVideo(
            id=radar_id(track.id, c.youtube_id),
            track_id=track.id,
            youtube_id=c.youtube_id,
            url=c.url,
            title=c.title,
            channel=c.channel,
            channel_subscribers=c.channel_subscribers,
            variant_type=t,
            match_pct=pct[c.youtube_id],
            views=c.views or 0,
            found_at=when,
            duration_sec=c.duration_sec,
            published_at=c.published_at or None,
            audio_pct=None if heard.get(c.youtube_id) is None else round(heard[c.youtube_id], 1),
            audio_judge="listener" if c.youtube_id in same else "fingerprint" if heard.get(c.youtube_id) is not None else None,
            audio_speed=getattr(heard.get(c.youtube_id), "tempo", None),
            audio_pitch=getattr(heard.get(c.youtube_id), "pitch", None),
        )
        for c, t in kept
    ]
    done = f"Gata: {len(videos)} variante neoficiale"
    if confirmed := sum(confirmed_by_audio(heard.get(v.youtube_id)) for v in videos):
        done += f", {confirmed} confirmate după sunet"
    if others:
        done += f", {others} scoase (altă înregistrare)"
    if found.skipped:
        done += f"; cota YouTube s-a terminat, am sărit: {', '.join(found.skipped)}"
    return finish(redis, job_id, videos, done)


def scan(job_id: str, payload: dict) -> None:
    import redis as redis_lib

    redis = redis_lib.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
    try:
        run(job_id, RadarScanJob.model_validate(payload), redis)
    except Exception as exc:
        report(redis, job_id, status="failed", progress=0, error=f"Radarul s-a oprit: {exc}")
        raise
