from __future__ import annotations

import argparse
import base64
import json
import os
import urllib.request
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from multivers_contracts.storage import repo_root


FIXTURES = Path(__file__).parent.parent / "fixtures" / "protectie"
REPORT = Path("data/radar/protectie.json")
CATALOG_FORMAT = "multivers-catalog/1"
LICENSE_FORMAT = "multivers-licenta/1"
DECISION_FORMAT = "multivers-decizie-clona/1"
ACTIONS = ("licenta", "eliminare", "venituri", "rezolvat")
BY = {"artist": "Artistul", "label": "Casa de discuri"}


def report_path() -> Path:
    return REPORT if REPORT.is_absolute() else repo_root() / REPORT


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def load(path: Path | None = None) -> dict:
    try:
        return json.loads((path or report_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"samples": {}}


def save(report: dict, path: Path | None = None) -> Path:
    path = path or report_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
    return path


def api_get(path: str, api: str | None = None):
    url = (api or os.environ.get("MULTIVERS_API_URL") or "http://127.0.0.1:8000").rstrip("/") + path
    with urllib.request.urlopen(url, timeout=3) as r:
        return json.load(r)


def catalog(api: str | None = None) -> tuple[str, list[dict]]:
    try:
        items = api_get("/tracks", api)
    except (OSError, ValueError):
        items = json.loads((repo_root() / "packages/contracts/mocks/tracks.json").read_text(encoding="utf-8"))
    tracks = [{"id": t["id"], "title": t["title"], "artist": t["artist"]} for t in (i.get("track", i) for i in items)]
    artists = [t["artist"] for t in tracks]
    return max(set(artists), key=artists.count, default=""), tracks


def canonical(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def sign_catalog(artist: str, tracks: Sequence[dict]) -> dict | None:
    try:
        from multivers_pqcrypto import sign
    except ImportError:
        return None
    message = canonical({"format": CATALOG_FORMAT, "artist": artist, "tracks": [{"id": t["id"], "title": t["title"]} for t in tracks]})
    signature, key_id = sign.sign(message)
    return {"algorithm": "ML-DSA-65", "key_id": key_id, "message": base64.b64encode(message).decode(),
            "signature": base64.b64encode(signature).decode(), "verified": sign.verify(message, signature, key_id), "signed_at": now()}


def passports(folder: Path | None = None) -> list[dict]:
    try:
        from multivers_pqcrypto import passport
    except ImportError:
        return []
    out = []
    for p in sorted((folder or repo_root() / "data/lansari").glob("rel_*/psp_*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            ok = passport.verify(data).ok
        except (OSError, ValueError):
            continue
        out.append({"id": data.get("id"), "track_id": data.get("track_id"), "title": data.get("title"),
                    "variant_type": data.get("variant_type"), "key_id": data.get("key_id"), "ok": ok})
    return out


def youtube_videos(artist: str) -> list[dict]:
    from .search import Searcher
    found = Searcher().search_track(artist, clone.SEARCHES).candidates
    return [{"youtube_id": c.youtube_id, "url": c.url, "title": c.title, "description": c.description, "channel": c.channel,
             "views": c.views or 0, "tags": c.tags} for c in found]


def fixture_videos() -> list[dict]:
    return json.loads((FIXTURES / "clone.json").read_text(encoding="utf-8"))


def check_clones(report: dict, artist: str, tracks: list[dict], videos: list[dict], demo: bool) -> dict:
    from . import clone, mostre
    audio = {v["youtube_id"]: v["audio_pct"] for v in videos if v.get("audio_pct") is not None}
    report.update(artist=artist, catalog=[{"track_id": t["id"], "title": t["title"]} for t in tracks if t["artist"] == artist],
                  signature=sign_catalog(artist, [t for t in tracks if t["artist"] == artist]), passports=passports(),
                  clones=[c.as_dict() for c in clone.scan(videos, artist, tracks, audio)], clones_at=now(), demo=demo)
    return report


def check_samples(report: dict, track_id: str, master: Sequence[int], library: list[dict]) -> dict:
    from . import clone, mostre
    found = mostre.find(master, library, skip=[f"mst_{track_id}"])
    report.setdefault("samples", {})[track_id] = {"checked_at": now(), "duration_sec": round(len(master) * mostre.FRAME_SEC, 1),
                                                  "library_size": len(library), "items": [s.as_dict() for s in found]}
    return report


def signed(body: dict) -> dict:
    from multivers_pqcrypto import sign
    signature, key_id = sign.sign(canonical(body))
    return {**body, "key_id": key_id, "signature": base64.b64encode(signature).decode(), "verified": sign.verify(canonical(body), signature, key_id)}


def decide_clone(report: dict, youtube_id: str, action: str, by: str) -> dict:
    if action not in ACTIONS:
        raise ValueError(f"Acțiune necunoscută: {action}.")
    c = next((c for c in report.get("clones", []) if c["youtube_id"] == youtube_id), None)
    if c is None:
        raise ValueError(f"Nu există clona {youtube_id}.")
    if action == "rezolvat" and not c.get("decision"):
        raise ValueError("Întâi trimiți o cerere, apoi o marchezi rezolvată.")
    step = signed({"format": DECISION_FORMAT, "action": action, "youtube_id": youtube_id, "url": c["url"], "title": c["title"],
                   "channel": c["channel"], "artist": report.get("artist"), "by": by, "at": now(),
                   "catalog_key_id": (report.get("signature") or {}).get("key_id")})
    c.setdefault("history", []).append(step)
    c["status"] = "rezolvat" if action == "rezolvat" else "trimis"
    if action != "rezolvat":
        c["decision"] = step
    return report


def license_sample(report: dict, track_id: str, ref_id: str, by: str) -> dict:
    from multivers_pqcrypto import sign
    items = [i for i in report.get("samples", {}).get(track_id, {}).get("items", []) if i["ref_id"] == ref_id]
    if not items:
        raise ValueError(f"Nu există fragmentul {ref_id} în {track_id}.")
    at = now()
    for i in items:
        body = {"format": LICENSE_FORMAT, "track_id": track_id, "ref_id": ref_id, "title": i["title"], "artist": i["artist"],
                "start_sec": i["start_sec"], "end_sec": i["end_sec"], "by": by, "at": at}
        signature, key_id = sign.sign(canonical(body))
        i.update(licensed=True, license={**body, "key_id": key_id, "signature": base64.b64encode(signature).decode(),
                                         "verified": sign.verify(canonical(body), signature, key_id)})
    return report


def demo(path: Path | None = None) -> Path:
    from . import clone, mostre
    artist, tracks = catalog("http://127.0.0.1:9")
    report = check_clones({"samples": {}}, artist, tracks, fixture_videos(), demo=True)
    library = mostre.load_library(FIXTURES / "mostre")
    for p in sorted((FIXTURES / "master").glob("trk_*.json")):
        check_samples(report, p.stem, json.loads(p.read_text(encoding="utf-8")), library)
    return save(report, path)


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m multivers_radar.protectie")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--iesire", type=Path)
    c = sub.add_parser("clone")
    c.add_argument("--api")
    p = sub.add_parser("piesa")
    p.add_argument("track_id")
    p.add_argument("master", type=Path, nargs="?")
    p.add_argument("--api")
    m = sub.add_parser("mostra")
    m.add_argument("fisier", type=Path)
    m.add_argument("--titlu", required=True)
    m.add_argument("--artist", required=True)
    m.add_argument("--licentiat", action="store_true")
    li = sub.add_parser("licenta")
    li.add_argument("track_id")
    li.add_argument("ref_id")
    li.add_argument("--de", choices=sorted(BY), default="label")
    dc = sub.add_parser("decizie")
    dc.add_argument("youtube_id")
    dc.add_argument("actiune", choices=ACTIONS)
    dc.add_argument("--de", choices=sorted(BY), default="label")
    a = ap.parse_args(argv)
    if a.cmd == "demo":
        print(f"Raport demo: {demo(a.iesire)}")
    elif a.cmd == "clone":
        artist, tracks = catalog(a.api)
        real = bool(os.environ.get("YOUTUBE_API_KEY"))
        report = check_clones(load(), artist, tracks, youtube_videos(artist) if real else fixture_videos(), demo=not real)
        print(f"{len(report['clones'])} clone posibile pentru {artist}: {save(report)}")
    elif a.cmd == "piesa":
        from . import mostre
        library = mostre.load_library(mostre.library_dir(), FIXTURES / "mostre")
        if a.master:
            master = mostre.fingerprint(a.master, 0, None)
        else:
            from .match import fingerprint_key
            master = fingerprint_key(api_get(f"/tracks/{a.track_id}", a.api)["master_key"], 0, None)
        report = check_samples(load(), a.track_id, master, library)
        items = report["samples"][a.track_id]["items"]
        print(f"{len(items)} fragmente găsite în {len(library)} piese de referință: {save(report)}")
    elif a.cmd == "decizie":
        report = load() if report_path().exists() else load(FIXTURES / "raport.json")
        save(decide_clone(report, a.youtube_id, a.actiune, BY[a.de]))
        print(json.dumps({"ok": True}))
    elif a.cmd == "licenta":
        report = load() if report_path().exists() else load(FIXTURES / "raport.json")
        save(license_sample(report, a.track_id, a.ref_id, BY[a.de]))
        print(json.dumps({"ok": True}))
    else:
        from . import mostre
        e = mostre.add(a.fisier, a.titlu, a.artist, a.licentiat)
        print(f"Adăugată în bibliotecă: {e['id']}")


if __name__ == "__main__":
    main()
