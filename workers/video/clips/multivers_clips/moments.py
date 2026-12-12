"""Ce bucăți dintr-o înregistrare devin Reels: intervalul ales de om, momentele bune sau capitolele.

Trei moduri, pe aceeași linie de timp (`timeline.Timeline`):
- `selected_range`: omul a ales intervalul. Rămâne exact cum l-a ales; primește doar avertismente.
- `highlights`: momentele bune, fiecare între două limite curate, cu durata între `min_sec` și `max_sec`.
- `chapters`: toată înregistrarea, împărțită la schimbările mari (vorbire ↔ muzică).

Un moment începe și se termină doar pe o limită din linia de timp. Când nu există una potrivită, momentul e marcat
cu un avertisment și trebuie văzut de un om înainte să plece undeva.
"""

from __future__ import annotations

from dataclasses import dataclass

from .timeline import MUSIC, SILENCE, SPEECH, UNCERTAIN, Boundary, Span, Timeline

MIN_SEC, MAX_SEC = 8.0, 20.0
INNER_KINDS = {"section": 0.4, "scene": 0.6, "pause": 0.6}  # limitele din interiorul unui capitol și tăria minimă
SELECTED, HIGHLIGHTS, CHAPTERS = "selected_range", "highlights", "chapters"


@dataclass(frozen=True)
class Moment:
    start: float
    end: float
    kind: str
    score: float = 0.0
    reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def needs_review(self) -> bool:
        return bool(self.warnings)


def _kind_at(timeline: Timeline, start: float, end: float) -> tuple[str, float]:
    """Felul care ocupă cel mai mult din [start, end) și încrederea lui."""
    best: dict[str, float] = {}
    conf: dict[str, float] = {}
    for span in timeline.spans:
        overlap = min(span.end, end) - max(span.start, start)
        if overlap > 0:
            best[span.kind] = best.get(span.kind, 0.0) + overlap
            conf[span.kind] = max(conf.get(span.kind, 0.0), span.confidence)
    if not best:
        return UNCERTAIN, 0.0
    kind = max(best, key=best.get)
    return kind, conf[kind]


def _score(timeline: Timeline, start: float, end: float) -> float:
    kind, confidence = _kind_at(timeline, start, end)
    if kind in (SILENCE, UNCERTAIN):
        return 0.0
    return round(confidence * (0.5 + 0.5 * timeline.energy(start, end)), 4)


def chapters(timeline: Timeline, min_sec: float = MIN_SEC) -> list[Moment]:
    """Toată înregistrarea, tăiată la schimbările mari. Bucățile scurte se lipesc de vecina lor; liniștea lungă cade."""
    spans = [s for s in timeline.spans if s.duration > 0]
    merged: list[Span] = []
    for span in spans:
        if merged and (span.duration < min_sec or merged[-1].duration < min_sec) and SILENCE not in (span.kind, merged[-1].kind):
            last = merged[-1]
            longer = last if last.duration >= span.duration else span
            merged[-1] = Span(last.start, span.end, longer.kind, longer.confidence)
        else:
            merged.append(span)
    out = []
    for span in merged:
        if span.kind == SILENCE:
            continue
        warnings = (("UNCERTAIN",) if span.kind == UNCERTAIN else ()) + (("SHORT",) if span.duration < min_sec else ())
        out.append(Moment(span.start, span.end, span.kind, _score(timeline, span.start, span.end), ("CLASS_CHANGE",), warnings))
    return out


def _inner_boundaries(timeline: Timeline, start: float, end: float) -> list[Boundary]:
    return [b for b in timeline.boundaries
            if start < b.time < end and b.strength >= INNER_KINDS.get(b.kind, 2.0)]


def highlights(timeline: Timeline, min_sec: float = MIN_SEC, max_sec: float = MAX_SEC, limit: int | None = None) -> list[Moment]:
    """Momentele bune: cel mult unul din fiecare capitol, între două limite, cu durata între min_sec și max_sec."""
    out: list[Moment] = []
    for chapter in chapters(timeline, min_sec):
        if chapter.kind == UNCERTAIN or chapter.duration < min_sec:
            continue  # ce nu e clar nu se alege singur; rămâne pentru modul „interval”, ales de om
        if chapter.duration <= max_sec:
            out.append(Moment(chapter.start, chapter.end, chapter.kind, chapter.score, ("WHOLE_CHAPTER",)))
            continue
        cuts = [chapter.start] + [b.time for b in _inner_boundaries(timeline, chapter.start, chapter.end)] + [chapter.end]
        options = [(a, b) for i, a in enumerate(cuts) for b in cuts[i + 1:] if min_sec <= b - a <= max_sec]
        if options:
            # cel mai bun scor; la egalitate, cel care începe mai devreme
            a, b = max(options, key=lambda ab: (_score(timeline, *ab), -ab[0]))
            out.append(Moment(a, b, chapter.kind, _score(timeline, a, b), ("BETWEEN_BOUNDARIES",)))
            continue
        # nicio pereche de limite la distanța potrivită: cea mai tare fereastră de max_sec, de văzut de un om
        starts = [chapter.start + 0.5 * k for k in range(int((chapter.duration - max_sec) / 0.5) + 1)]
        a = max(starts, key=lambda t: (_score(timeline, t, t + max_sec), -t))
        warnings = tuple(w for w, t in (("START_INSIDE_MOMENT", a), ("END_INSIDE_MOMENT", a + max_sec))
                         if timeline.near_boundary(t) is None and abs(t - chapter.start) > 0.01 and abs(t - chapter.end) > 0.01)
        out.append(Moment(round(a, 2), round(a + max_sec, 2), chapter.kind, _score(timeline, a, a + max_sec),
                          ("LOUDEST_WINDOW",), warnings))
    if limit is not None and len(out) > limit:
        out = sorted(sorted(out, key=lambda m: -m.score)[:limit], key=lambda m: m.start)
    return out


def selected_range(timeline: Timeline, start: float, end: float, min_sec: float = 3.0, max_sec: float = 90.0) -> Moment:
    """Intervalul ales de om, neschimbat. Avertismentele spun ce ar trebui să verifice înainte de publicare."""
    if not 0 <= start < end:
        raise ValueError("Intervalul trebuie să aibă începutul înaintea sfârșitului, de la 0 în sus.")
    if end > timeline.duration + 0.05:
        raise ValueError(f"Intervalul se termină la {end:.2f} s, dar înregistrarea are {timeline.duration:.2f} s.")
    kind, _ = _kind_at(timeline, start, end)
    warnings = []
    if timeline.near_boundary(start) is None:
        warnings.append("START_INSIDE_MOMENT")
    if timeline.near_boundary(end) is None:
        warnings.append("END_INSIDE_MOMENT")
    if any(start + 0.35 < b.time < end - 0.35 for b in timeline.boundaries if b.kind == "class"):
        warnings.append("CROSSES_CLASS_CHANGE")
    if any(s.kind == UNCERTAIN and min(s.end, end) - max(s.start, start) > 0 for s in timeline.spans):
        warnings.append("UNCERTAIN")
    if end - start < min_sec:
        warnings.append("SHORT")
    if end - start > max_sec:
        warnings.append("LONG")
    return Moment(start, end, kind, _score(timeline, start, end), ("SELECTED_BY_USER",), tuple(warnings))


def plan_moments(timeline: Timeline, mode: str, start: float | None = None, end: float | None = None,
                 min_sec: float = MIN_SEC, max_sec: float = MAX_SEC, limit: int | None = None) -> list[Moment]:
    if mode == SELECTED:
        if start is None or end is None:
            raise ValueError("Modul „interval” are nevoie de început și de sfârșit.")
        return [selected_range(timeline, start, end)]
    if mode == HIGHLIGHTS:
        return highlights(timeline, min_sec, max_sec, limit)
    if mode == CHAPTERS:
        return chapters(timeline, min_sec)
    raise ValueError(f"Mod necunoscut: {mode}. Alege {SELECTED}, {HIGHLIGHTS} sau {CHAPTERS}.")


__all__ = ["Moment", "chapters", "highlights", "selected_range", "plan_moments", "SELECTED", "HIGHLIGHTS", "CHAPTERS",
           "MUSIC", "SPEECH"]
