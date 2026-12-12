from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from multivers_contracts import ProcessStatus, RadarStatus, RadarVideo, TrackListItem

NUME = {"sped_up": "Sped Up", "slowed_reverb": "Slowed + Reverb", "bass_boost": "Bass Boost", "acapella": "Acapella",
        "karaoke": "Instrumental", "mashup": "Mashup", "original": "Reurcare", "nightcore": "Nightcore", "8d": "8D"}
FARA_CONTRACT = {"nightcore", "8d"}


def eticheta(v: RadarVideo) -> str:
    t = v.title.lower()
    if "nightcore" in t:
        return "nightcore"
    if re.search(r"\b8\s?d\b", t):
        return "8d"
    return str(v.variant_type)


def oficiale(item: TrackListItem) -> set[str]:
    return {str(v.type) for v in item.variants if v.status == ProcessStatus.ready}


def numarate(videos: list[RadarVideo]) -> list[RadarVideo]:
    return [v for v in videos if v.status != RadarStatus.ignored]


def cerere(videos: list[RadarVideo]) -> list[tuple[str, int]]:
    views: dict[str, int] = defaultdict(int)
    for v in numarate(videos):
        if v.variant_type != "original":
            views[eticheta(v)] += v.views
    return sorted(views.items(), key=lambda kv: kv[1], reverse=True)


def catalog(items: list[TrackListItem], videos: list[RadarVideo]) -> list[dict]:
    rows = []
    for item in items:
        mine = [v for v in videos if v.track_id == item.track.id]
        bars = cerere(mine)
        have = oficiale(item)
        lipsa = [(k, n) for k, n in bars if k not in have]
        total = sum(n for _, n in bars)
        aur = sum(n for _, n in lipsa)
        rows.append({"track_id": item.track.id, "title": item.track.title, "artist": item.track.artist, "aur": aur, "total": total,
                     "acoperire_pct": round((total - aur) / total * 100) if total else 100, "lipsa": lipsa, "oficiale": sorted(have),
                     "videos": len(numarate(mine))})
    return sorted(rows, key=lambda r: (r["aur"], r["total"]), reverse=True)


def alerte(videos: list[RadarVideo], inainte: dict[str, int], prag_pct: float = 100, minim: int = 10_000) -> list[dict]:
    acum: dict[tuple[str, str], int] = defaultdict(int)
    vechi: dict[tuple[str, str], int] = defaultdict(int)
    for v in numarate(videos):
        if v.variant_type == "original":
            continue
        k = (v.track_id, eticheta(v))
        acum[k] += v.views
        vechi[k] += inainte.get(v.youtube_id, 0)
    out = []
    for k, n in acum.items():
        crestere = n - vechi[k]
        pct = round(crestere / vechi[k] * 100) if vechi[k] else None
        if crestere >= minim and (pct is None or pct >= prag_pct):
            out.append({"track_id": k[0], "eticheta": k[1], "acum": n, "inainte": vechi[k], "crestere": crestere, "pct": pct})
    return sorted(out, key=lambda a: (a["pct"] if a["pct"] is not None else -1, a["crestere"]), reverse=True)


def vineri(d: date) -> date:
    return d + timedelta(days=(4 - d.weekday()) % 7)


def calendar(bars: list[tuple[str, int]], start: date, clipuri: int = 12, ore: tuple[str, ...] = ("19:00", "21:00"),
             fara: set[str] = FARA_CONTRACT) -> list[dict]:
    bars = [(k, n) for k, n in bars if k not in fara and n > 0]
    if not bars:
        return []
    total = sum(n for _, n in bars)
    cote = [max(1, round(clipuri * n / total)) for _, n in bars]
    out = []
    zi = vineri(start)
    for i, ((k, n), cota) in enumerate(zip(bars, cote)):
        lansare = zi + timedelta(weeks=i)
        out.append({"cand": datetime.combine(lansare, time()), "ce": "lansare", "eticheta": k,
                    "titlu": f"Lansare {NUME.get(k, k)}", "cota_pct": round(n / total * 100)})
        for j in range(cota):
            h = time.fromisoformat(ore[j % len(ore)])
            out.append({"cand": datetime.combine(lansare + timedelta(days=j // len(ore)), h), "ce": "clip", "eticheta": k,
                        "titlu": f"Clip {j + 1}/{cota} · {NUME.get(k, k)}", "cota_pct": round(n / total * 100)})
    return sorted(out, key=lambda e: e["cand"])


def ics(events: list[dict], piesa: str, tz: str = "Europe/Bucharest") -> str:
    uid = re.sub(r"\W+", "-", piesa.lower()).strip("-")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Multivers//Calendar//RO", "CALSCALE:GREGORIAN"]
    for i, e in enumerate(events):
        start = e["cand"].strftime("%Y%m%dT%H%M%S")
        dt = f"DTSTART;VALUE=DATE:{e['cand']:%Y%m%d}" if e["ce"] == "lansare" else f"DTSTART;TZID={tz}:{start}"
        lines += ["BEGIN:VEVENT", f"UID:{uid}-{i}-{start}@multivers", f"DTSTAMP:{start}Z", dt, f"SUMMARY:{piesa} · {e['titlu']}", "END:VEVENT"]
    return "\r\n".join(lines + ["END:VCALENDAR"]) + "\r\n"


def content_id(videos: list[RadarVideo], prag_pct: float = 85) -> list[dict]:
    rows = [v for v in numarate(videos) if v.match_pct >= prag_pct and v.status in (RadarStatus.new, RadarStatus.claimed)]
    rows.sort(key=lambda v: (v.status == RadarStatus.claimed, -v.views))
    return [{"id": v.id, "track_id": v.track_id, "youtube_id": v.youtube_id, "url": v.url, "title": v.title, "channel": v.channel,
             "views": v.views, "eticheta": eticheta(v), "match_pct": v.match_pct, "revendicat": v.status == RadarStatus.claimed} for v in rows]


def csv_content_id(rows: list[dict], isrc: dict[str, str]) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["video_id", "url", "titlu", "canal", "vizualizari", "tip", "potrivire_pct", "isrc", "stare"])
    for r in rows:
        w.writerow([r["youtube_id"], r["url"], r["title"], r["channel"], r["views"], NUME.get(r["eticheta"], r["eticheta"]),
                    r["match_pct"], isrc.get(r["track_id"], ""), "revendicat" if r["revendicat"] else "de revendicat"])
    return out.getvalue()
