"""Reels dintr-o înregistrare cu sunetul ei (concert, interviu): plan, previzualizare, randare, verificare.

    python -m multivers_clips.reels concert.mp4 --mod momente --iesire data/reels/concert
    python -m multivers_clips.reels concert.mp4 --mod capitole --doar-plan
    python -m multivers_clips.reels interviu.mp4 --mod interval --de-la 23 --pana-la 34
    python -m multivers_clips.reels concert.mp4 --mod momente --clip c0002000-0003800 --centru 0.7 --blocheaza cadru

Totul se face pe calculatorul acesta: nimic nu se urcă, nu se publică și nu se trimite nicăieri.
În folderul de ieșire rămân: `plan.json` (ce s-a hotărât și ce a blocat omul), câte un `.mp4` și un `.jpg`
(previzualizarea: trei cadre din filmare cu dreptunghiul cadrului desenat) pentru fiecare clip și `raport.json`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from .cut import FPS, probe_size
from .framing import CropDecision, decide_crop
from .moments import CHAPTERS, HIGHLIGHTS, MAX_SEC, MIN_SEC, SELECTED, plan_moments
from .plan import FAILED, READY, REVIEW, Plan, PlanError, PlannedClip, fingerprint, from_moments, load, merge_locked, save
from .timeline import Timeline, build_timeline
from .verify import INSTAGRAM_REELS, verify_export

MODES = {"interval": SELECTED, "momente": HIGHLIGHTS, "capitole": CHAPTERS}
FADE_IN, FADE_OUT = 0.03, 0.15


def _ffmpeg(args: list[str]) -> None:
    done = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"ffmpeg a eșuat: {done.stderr.strip()[-400:]}")


def build_plan(src: Path, mode: str, start: float | None = None, end: float | None = None, min_sec: float = MIN_SEC,
               max_sec: float = MAX_SEC, limit: int | None = None, framing: str = "artist",
               old: Plan | None = None, timeline: Timeline | None = None) -> tuple[Plan, Timeline]:
    """Planul pentru o înregistrare: momentele, apoi un cadru fix pentru fiecare. Ce a blocat omul rămâne."""
    timeline = timeline or build_timeline(src)
    moments = plan_moments(timeline, mode, start, end, min_sec, max_sec, limit)
    fresh = Plan(mode=mode, source=fingerprint(src),
                 settings={"min_sec": min_sec, "max_sec": max_sec, "limit": limit, "framing": framing,
                           "profile": INSTAGRAM_REELS.name},
                 clips=from_moments(moments), notes=list(timeline.notes))
    plan = merge_locked(old, fresh)
    size = probe_size(src)
    for clip in plan.clips:
        if clip.locks.get("crop") and clip.crop:
            continue
        clip.crop = decide_crop(src, clip.start, clip.duration, mode=framing, size=size).to_dict()
    return plan, timeline


def set_manual_crop(plan: Plan, src: Path, center: float, clip_id: str | None = None) -> None:
    """Corecția omului: mijlocul cadrului (0 = stânga, 1 = dreapta) pentru un clip sau pentru toate."""
    size = probe_size(src)
    for clip in ([plan.clip(clip_id)] if clip_id else plan.clips):
        clip.crop = decide_crop(src, clip.start, clip.duration, manual_center=center, size=size).to_dict()


def set_locks(plan: Plan, what: str, clip_id: str | None = None) -> None:
    for clip in ([plan.clip(clip_id)] if clip_id else plan.clips):
        if what in ("interval", "tot"):
            clip.locks["range"] = True
        if what in ("cadru", "tot"):
            clip.locks["crop"] = True


def render(src: Path, clip: PlannedClip, dst: Path) -> None:
    """Un Reel: bucata [start, end) cu sunetul ei, cadrul fix din plan, profilul Instagram Reels."""
    crop = CropDecision.from_dict(clip.crop)
    fade_out = max(0.0, clip.duration - FADE_OUT)
    _ffmpeg(["-ss", f"{clip.start:.3f}", "-t", f"{clip.duration:.3f}", "-i", str(src),
             "-vf", f"{crop.filter},fps={FPS}",
             "-af", f"afade=t=in:st=0:d={FADE_IN},afade=t=out:st={fade_out:.3f}:d={FADE_OUT}",
             "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-crf", "20", "-bf", "2",
             "-g", str(FPS // 2), "-flags", "+cgop", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
             "-map_metadata", "-1", "-movflags", "+faststart", str(dst)])


def preview(src: Path, clip: PlannedClip, dst: Path) -> None:
    """Trei cadre din filmare (început, mijloc, sfârșit) cu dreptunghiul cadrului desenat peste ele."""
    crop = CropDecision.from_dict(clip.crop)
    geo = crop.geometry
    x, w = round(crop.origin_x / geo.scale), round(geo.out_w / geo.scale)
    y, h = round(crop.origin_y * geo.src_h / geo.scaled_h), round(geo.out_h * geo.src_h / geo.scaled_h)
    times = [clip.start + min(0.5, clip.duration / 4), clip.start + clip.duration / 2, clip.end - min(0.5, clip.duration / 4)]
    args: list[str] = []
    for t in times:
        args += ["-ss", f"{t:.3f}", "-i", str(src)]
    box = f"drawbox=x={x}:y={y}:w={min(w, geo.src_w - x)}:h={min(h, geo.src_h - y)}:color=lime:t=8,scale=640:-2"
    graph = ";".join(f"[{i}:v]{box}[v{i}]" for i in range(3)) + ";[v0][v1][v2]vstack=inputs=3"
    _ffmpeg([*args, "-filter_complex", graph, "-frames:v", "1", "-q:v", "4", str(dst)])


def finish(clip: PlannedClip, verification) -> None:
    """Starea clipului: verificarea fișierului, coborâtă la REVIEW dacă momentul sau cadrul cer o privire de om."""
    clip.verification = verification.to_dict()
    status = verification.status
    if status == READY and (clip.warnings or (clip.crop or {}).get("needs_review")):
        status = REVIEW
    clip.status = status


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m multivers_clips.reels", description="Reels dintr-o înregistrare cu sunetul ei.")
    parser.add_argument("sursa", type=Path, help="înregistrarea (video cu sunet)")
    parser.add_argument("--mod", choices=list(MODES), default="momente", help="interval = ales de tine; momente = cele mai bune; capitole = toată înregistrarea")
    parser.add_argument("--de-la", type=float, help="începutul intervalului, în secunde (modul interval)")
    parser.add_argument("--pana-la", type=float, help="sfârșitul intervalului, în secunde (modul interval)")
    parser.add_argument("--min", type=float, default=MIN_SEC, help="cea mai scurtă durată a unui moment (secunde)")
    parser.add_argument("--max", type=float, default=MAX_SEC, help="cea mai lungă durată a unui moment (secunde)")
    parser.add_argument("--cate", type=int, help="cel mult atâtea momente bune")
    parser.add_argument("--iesire", type=Path, help="folderul de ieșire (implicit data/reels/<numele înregistrării>)")
    parser.add_argument("--plan", type=Path, help="fișierul de plan (implicit <ieșire>/plan.json)")
    parser.add_argument("--incadrare", choices=["artist", "mijloc"], default="artist")
    parser.add_argument("--clip", help="clipul la care se aplică --centru și --blocheaza (implicit toate)")
    parser.add_argument("--centru", type=float, help="corecția ta: mijlocul cadrului, 0 = stânga, 1 = dreapta")
    parser.add_argument("--blocheaza", choices=["interval", "cadru", "tot"], help="ce rămâne neschimbat la rulările următoare")
    parser.add_argument("--doar-plan", action="store_true", help="fără randare: doar planul și previzualizările")
    args = parser.parse_args(argv)

    src: Path = args.sursa
    if not src.is_file():
        print(f"Nu găsesc înregistrarea {src}. Verifică drumul.", file=sys.stderr)
        return 2
    out = args.iesire or Path("data") / "reels" / src.stem
    out.mkdir(parents=True, exist_ok=True)
    plan_path = args.plan or out / "plan.json"
    started = time.perf_counter()
    try:
        old = load(plan_path)
        if old is not None and old.mode != MODES[args.mod]:
            old = None if not any(c.locks.get("range") or c.locks.get("crop") for c in old.clips) else old
        plan, _ = build_plan(src, MODES[args.mod], args.de_la, args.pana_la, args.min, args.max, args.cate, args.incadrare, old)
        if args.centru is not None:
            set_manual_crop(plan, src, args.centru, args.clip)
        if args.blocheaza:
            set_locks(plan, args.blocheaza, args.clip)
        save(plan, plan_path)
    except (PlanError, ValueError) as err:
        print(str(err), file=sys.stderr)
        return 2
    analysis_sec = time.perf_counter() - started

    for index, clip in enumerate(plan.clips, start=1):
        name = f"reel-{index:02d}-{clip.id}"
        try:
            preview(src, clip, out / f"{name}.jpg")
        except RuntimeError as err:
            clip.warnings.append("NO_PREVIEW")
            print(f"{name}: previzualizarea nu s-a putut face ({err}).", file=sys.stderr)
        if args.doar_plan:
            continue
        target = out / f"{name}.mp4"
        try:
            render(src, clip, target)
            finish(clip, verify_export(target, expected_sec=clip.duration))
            clip.output = target.name
        except RuntimeError as err:
            clip.status, clip.verification = FAILED, {"status": FAILED, "error": str(err)[-300:]}
        save(plan, plan_path)

    report = {"source": plan.source["name"], "mode": plan.mode, "analysis_sec": round(analysis_sec, 2),
              "total_sec": round(time.perf_counter() - started, 2), "notes": plan.notes,
              "clips": [{"id": c.id, "start": c.start, "end": c.end, "kind": c.kind, "status": c.status,
                         "warnings": c.warnings, "crop_status": (c.crop or {}).get("status"),
                         "crop_source": (c.crop or {}).get("source"), "crop_x": (c.crop or {}).get("origin_x"),
                         "locks": c.locks, "output": c.output,
                         "problems": [k["name"] for k in (c.verification or {}).get("checks", []) if not k["ok"]]}
                        for c in plan.clips]}
    (out / "raport.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in report["clips"]:
        extra = ", ".join(row["warnings"] + row["problems"]) or "fără observații"
        print(f"{row['id']}  {row['start']:8.2f}–{row['end']:8.2f} s  {row['kind']:9s}  {row['status']:7s}  "
              f"cadru {row['crop_status']} ({row['crop_source']}, x={row['crop_x']})  {extra}")
    print(f"Plan: {plan_path}   Raport: {out / 'raport.json'}")
    return 1 if any(c.status == FAILED for c in plan.clips) else 0


if __name__ == "__main__":
    raise SystemExit(run())
