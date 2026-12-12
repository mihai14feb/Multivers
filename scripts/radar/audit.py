"""Audit offline al unui export Radar, fără modificarea datelor din aplicație."""

import argparse
import json
import re
import unicodedata
from pathlib import Path

if __package__:
    from .evaluare import TAG, citeste_scoruri
else:
    from evaluare import TAG, citeste_scoruri


ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/echipa/radar"
EXPORT = DOCS / "date/rampampam.json"
CACHE = ROOT / "data/radar/audio/scoruri.json"

CONFIRMED = "Confirmate"
UNCERTAIN = "Scor între 10 și 40 (exclusiv 40)"
UNHEARD = "Fără scor audio"
REJECTED = "Sub 10"
IGNORED = "Ignorate"
LABELS = {
    "sped_up": "Sped up", "slowed_reverb": "Slowed + reverb", "bass_boost": "Bass boost",
    "karaoke": "Karaoke", "acapella": "Acapella", "mashup": "Mashup", "original": "Original",
}


def category(video):
    if video["status"] == "ignored":
        return IGNORED
    score = video.get("audio_pct")
    if video.get("audio_judge") == "listener":
        return CONFIRMED
    if score is None:
        return UNHEARD
    if score >= 40:
        return CONFIRMED
    return REJECTED if score < 10 else UNCERTAIN


def reconcile(export, scores):
    """Un rând pe încărcare. Păstrăm deciziile ascultătorului și scorurile deja exportate."""
    unique = {}
    for row in export["radar"]:
        if row["track_id"] != export["track"]["id"]:
            raise ValueError("Exportul conține mai multe piese.")
        key = row["youtube_id"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", key):
            raise ValueError("ID YouTube invalid.")
        if key not in unique or row["found_at"] > unique[key]["found_at"]:
            unique[key] = row
    result = []
    for key, row in unique.items():
        if row.get("audio_pct") is None and row.get("audio_judge") != "listener" and key in scores:
            row = dict(row, audio_pct=scores[key])
        result.append(row)
    return sorted(result, key=lambda row: (-row["views"], row["youtube_id"]))


def compact(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum())


def check_type(video, track):
    """Ipoteze de verificat după confirmarea amprentei, fără reclasificare automată."""
    title = video["title"].casefold()
    kind = video["variant_type"]
    if kind == "karaoke" and not re.search(r"karaoke|instrumental|backing track|no vocals", title):
        return "Titlul nu indică un instrumental. Ascultă dacă vocea principală este prezentă."
    if re.search(r"\b(remix|bootleg|mashup|live|cover)\b", title):
        return "Titlul indică o altă versiune. Verifică înregistrarea de referință."
    duration, master = video.get("duration_sec"), track.get("duration_sec")
    if duration and master:
        if kind == "sped_up" and duration >= master:
            return "Durata nu este mai scurtă decât originalul. Verifică viteza și introducerea."
        if kind == "slowed_reverb" and duration <= master:
            return "Durata nu este mai lungă decât originalul. Verifică viteza și eventualele tăieturi."
    return None


def flag(video, track):
    """Motive de verificare umană. Nu schimbă scorul și nu decid drepturile."""
    title = video["title"].casefold()
    if track.get("duration_sec") and (video.get("duration_sec") or 0) > 3 * track["duration_sec"]:
        return "Durată de peste trei ori mai mare. Verifică dacă e o compilație."
    if reason := check_type(video, track):
        return reason
    if "official" in title or compact(video["channel"] or "") == compact(track["artist"]):
        return "Verifică sursa oficială și canalul."
    if compact(track["title"]) not in compact(title):
        return "Titlul piesei lipsește. Verifică dacă e aceeași piesă."
    if video["variant_type"] == "original":
        return "Posibilă reîncărcare a originalului. Verifică autorizarea."
    if category(video) != CONFIRMED and compact(track["artist"]) not in compact(title):
        return "Artistul lipsește din titlu. Verifică omonimele."
    return "Verifică tipul variantei și canalul."


def number(n):
    return f"{n:,}".replace(",", ".")


def clean(text):
    return re.sub(r"([\\|\[\]*`<>])", r"\\\1", " ".join(text.split()))


def table(rows, track):
    lines = [
        "| Video | Canal | Tip din export | Vizualizări | Scor audio | De verificat |",
        "|---|---|---|---:|---:|---|",
    ]
    for row in rows:
        score = row.get("audio_pct")
        pct = "—" if score is None else f"{score:.1f}".replace(".", ",") + " %"
        link = f"[{clean(row['title'])}](https://youtu.be/{row['youtube_id']})"
        lines.append(
            f"| {link} | {clean(row['channel'] or '—')} | {LABELS[row['variant_type']]} "
            f"| {number(row['views'])} | {pct} | {flag(row, track)} |"
        )
    return lines


def views(rows):
    return sum(row["views"] for row in rows)


def report(export, scores, tag):
    track = export["track"]
    videos = reconcile(export, scores)
    initial = reconcile(export, {})
    added = sum(row.get("audio_pct") is None and row["youtube_id"] in scores
                and row.get("audio_judge") != "listener" for row in initial)
    groups = {name: [r for r in videos if category(r) == name]
              for name in (CONFIRMED, UNCERTAIN, UNHEARD, REJECTED, IGNORED)}
    confirmed = groups[CONFIRMED]
    original = [row for row in confirmed if row["variant_type"] == "original"]
    changed = [row for row in confirmed if row["variant_type"] != "original"]
    channels = {row["channel"] for row in changed if row["channel"]}
    lines = [
        f"# Radar · {clean(track['artist'])} — {clean(track['title'])}",
        "",
        f"**{len(confirmed)} potriviri audio** în lot. Dintre ele, {len(changed)} încărcări etichetate ca variante "
        f"au {number(views(changed))} vizualizări pe {len(channels)} canale după numele afișat. "
        f"Separat, {len(original)} încărcări clasificate drept original au {number(views(original))} vizualizări.",
        "",
        f"Export din {export['exported_at']}, {len(videos)} ID-uri YouTube unice. "
        f"În export au fost {sum(category(row) == CONFIRMED for row in initial)} confirmări. "
        f"Am completat {added} scoruri lipsă din memoria locală ({tag}). "
        "Cifrele sunt o fotografie a lotului. Confirmarea audio nu stabilește titularul drepturilor, "
        "statutul Content ID sau veniturile. Tipul variantei provine din export.",
        "",
        "## Ce intră în total",
        "",
        "| Grup | Videouri cu potrivire audio | Vizualizări |",
        "|---|---:|---:|",
    ]
    for kind in sorted({r["variant_type"] for r in changed}):
        rows = [r for r in changed if r["variant_type"] == kind]
        lines.append(f"| {LABELS[kind]} | {len(rows)} | {number(views(rows))} |")
    lines.extend(["", "Confirmare la scor audio ≥ 40 % sau prin decizia ascultătorului. "
                  "Scorul din metadate nu poate confirma singur un video.", ""])
    if changed and views(changed):
        top = changed[0]
        share = f"{100 * top['views'] / views(changed):.1f}".replace(".", ",")
        lines.extend([f"Prima încărcare reprezintă **{share} %** din vizualizările variantelor. "
                      f"Fără ea rămân {number(views(changed) - top['views'])} vizualizări.", ""])
    for name in (UNCERTAIN, UNHEARD, REJECTED, IGNORED):
        lines.append(f"- {name} · {len(groups[name])} videouri în afara totalului")
    flagged = [r for r in changed if check_type(r, track)]
    if flagged:
        lines.extend(["", "## Înregistrare recunoscută, tip de verificat", "",
                      f"{len(flagged)} etichete de controlat. Dacă le punem deoparte temporar, "
                      f"rămân {len(changed) - len(flagged)} încărcări și {number(views(changed) - views(flagged))} "
                      "vizualizări. Verificarea urmărește mențiunile de remix sau interpretare, "
                      "karaoke fără indiciu de instrumental și duratele contrare vitezei declarate.", "",
                      *table(flagged, track)])
    lines.extend(["", "## Ordinea verificărilor", "",
                  "În fiecare grup, primele cinci după vizualizări. Cifrele individuale arată impactul "
                  "unei decizii. Motivele din ultima coloană sunt indicii pentru control, nu verdicte."])
    near = [r for r in groups[UNCERTAIN] if r["audio_pct"] >= 30]
    for heading, rows in (
        ("La cel mult 10 puncte sub prag · ascultă încă un fragment", near),
        ("Scor între 10 și 30 · verifică sursa și remixurile", [r for r in groups[UNCERTAIN] if r["audio_pct"] < 30]),
        ("Fără scor · verifică întâi dacă artistul corespunde", groups[UNHEARD]),
        ("Sub 10 · verifică dacă există alt master de referință", groups[REJECTED]),
        ("Controlul variantelor cu cel mai mare impact", changed),
        ("Originale confirmate · în afara cererii de variante", original),
    ):
        if rows:
            lines.extend(["", f"### {heading}", "", *table(rows[:5], track)])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, default=EXPORT)
    parser.add_argument("--scoruri", type=Path, default=CACHE)
    parser.add_argument("--tag", help="Versiunea și identificatorul masterului din scoruri.json")
    parser.add_argument("--raport", type=Path, default=DOCS / "AUDIT.md")
    args = parser.parse_args()
    data = json.loads(args.export.read_text(encoding="utf-8-sig"))
    if not args.tag and data["track"]["id"] != "trk_2d80dc925ac6":
        parser.error("Pentru altă piesă precizează --tag pentru masterul respectiv.")
    tag = args.tag or TAG
    scores = citeste_scoruri(args.scoruri, tag) if args.scoruri.exists() else {}
    args.raport.write_text(report(data, scores, tag), encoding="utf-8")


if __name__ == "__main__":
    main()
