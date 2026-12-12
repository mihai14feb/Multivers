from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote

from .audio import (
    AUDIO_MIN_PCT,
    AUDIO_OTHER_PCT,
    WORKERS,
    Download,
    Heard,
    Target,
    audio_dir,
    cached_clip,
    chromaprint_available,
    confirm_one,
    download,
    load_scores,
    references,
    score_tag,
    ytdlp_cmd,
)
from .metadata import speed

PER_VIDEO_SEC = 600.0
SCAN_EVERY = 20


def api_url() -> str:
    return (os.environ.get("MULTIVERS_API_URL") or os.environ.get("NEXT_PUBLIC_API_URL") or "http://localhost:8000").rstrip("/")


def call(base: str, path: str, method: str = "GET"):
    req = urllib.request.Request(f"{base}{path}", method=method, data=b"" if method == "POST" else None)
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.loads(res.read() or b"null")


def pending(videos: list[dict], scores: dict, tag: str, folder: Path) -> list[dict]:
    def todo(v: dict) -> bool:
        key = f"{v['youtube_id']}:{tag}"
        return key not in scores or (f"{key}:dovada" not in scores and cached_clip(folder, v["youtube_id"]) is not None)

    left = [v for v in videos if todo(v)]
    return sorted(left, key=lambda v: (cached_clip(folder, v["youtube_id"]) is None, -(v.get("match_pct") or 0), -(v.get("views") or 0)))


def verdict(h: Heard) -> str:
    if h >= AUDIO_MIN_PCT:
        return "confirmat"
    return "altă înregistrare" if h < AUDIO_OTHER_PCT else "nesigur"


def listen(
    track_id: str,
    base: str,
    workers: int = WORKERS,
    every: int = SCAN_EVERY,
    limit: int | None = None,
    fetch: Download = download,
    folder: Path | None = None,
    refs=None,
    out=print,
) -> dict[str, Heard | None]:
    track = call(base, f"/tracks/{quote(track_id)}")
    videos = call(base, f"/radar?track_id={quote(track_id)}")
    folder = folder or audio_dir()
    refs = refs or references(track["master_key"], track["id"])
    todo = pending(videos, load_scores(folder), score_tag(refs), folder)[:limit]
    out(f"{track['artist']} – {track['title']}: {len(videos)} videouri, {len(todo)} de ascultat, "
        f"{len(refs)} înregistrări de referință ({', '.join(n for n, _ in refs)})")
    results: dict[str, Heard | None] = {}
    since_scan, started = 0, time.monotonic()

    def scan() -> None:
        try:
            call(base, f"/tracks/{quote(track_id)}/radar/scan", "POST")
            out("  scanare nouă cerută")
        except OSError as exc:
            out(f"  scanarea n-a pornit: {exc}")

    def work(v: dict) -> Heard | None:
        target = Target(v["youtube_id"], v.get("duration_sec"), speed(v.get("duration_sec"), track.get("duration_sec")))
        return confirm_one(target, refs, folder, time.monotonic() + PER_VIDEO_SEC, fetch)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        jobs = {pool.submit(work, v): v for v in todo}
        for n, job in enumerate(as_completed(jobs), 1):
            v = jobs[job]
            try:
                h = job.result()
            except Exception as exc:
                h = None
                out(f"  eroare la {v['youtube_id']}: {exc}")
            results[v["youtube_id"]] = h
            label = "nedescărcat" if h is None else f"{h:.1f} % {verdict(h)}, tempo {h.tempo}, înălțime {h.pitch}, după {h.ref}"
            out(f"[{n}/{len(todo)} · {time.monotonic() - started:.0f} s] {v['title'][:60]} · {label}")
            since_scan += h is not None
            if every and since_scan >= every:
                scan()
                since_scan = 0
    if every and since_scan:
        scan()
    heard = [h for h in results.values() if h is not None]
    out(f"Gata în {time.monotonic() - started:.0f} s: {len(heard)} ascultate, {sum(h >= AUDIO_MIN_PCT for h in heard)} confirmate, "
        f"{sum(h < AUDIO_OTHER_PCT for h in heard)} altă înregistrare, {len(results) - len(heard)} nedescărcate")
    return results


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Ascultă toate videourile neascultate ale unei piese.")
    p.add_argument("piesa", help="id-ul piesei, de exemplu trk_2d80dc925ac6")
    p.add_argument("--api", default=api_url())
    p.add_argument("--fire", type=int, default=WORKERS, help="câte videouri deodată")
    p.add_argument("--la-fiecare", type=int, default=SCAN_EVERY, help="o scanare nouă după atâtea videouri ascultate")
    p.add_argument("--cel-mult", type=int, default=None, help="câte videouri, cel mult")
    p.add_argument("--fara-scanari", action="store_true", help="doar ascultă și scrie scorurile, fără scanări noi în API")
    args = p.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")
    if not chromaprint_available():
        print("Lipsește ffmpeg cu Chromaprint (ffmpeg -muxers trebuie să arate chromaprint).", file=sys.stderr)
        return 1
    if ytdlp_cmd() is None:
        print("Lipsește yt-dlp.", file=sys.stderr)
        return 1
    try:
        listen(args.piesa, args.api.rstrip("/"), args.fire, 0 if args.fara_scanari else args.la_fiecare, args.cel_mult, out=lambda s: print(s, flush=True))
    except OSError as exc:
        print(f"Nu pot începe: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
