"""Reface dovezile cache-ului v2 pentru Rampampam din fragmente locale, fără scanare."""

import argparse
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .proba import MASTER, ROOT
else:
    from proba import MASTER, ROOT

from multivers_radar.audio import AUDIO_MIN_PCT, cached_clip, score_tag
from multivers_radar.match import FingerprintError
from multivers_radar.metadata import speed
from multivers_radar.speed import best_match, reference_file

TRACK = "trk_2d80dc925ac6"
FOLDER = ROOT / "data/radar/audio"
CACHE = FOLDER / "scoruri.json"
DB = ROOT / "apps/api/data/multivers.db"
OUTPUT = FOLDER.parent / "recuperare" / TRACK


def atomic_json(path, value):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        new = Path(tmp) / path.name
        new.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        new.replace(path)


def rows(db):
    query = "SELECT data FROM record WHERE kind='radar' AND track_id=?"
    return [json.loads(row[0]) for row in db.execute(query, (TRACK,))]


def publish():
    from multivers_contracts import RadarVideo

    scores = json.loads(CACHE.read_text(encoding="utf-8"))
    ready = {}
    for file in OUTPUT.glob("*.json"):
        entry = json.loads(file.read_text(encoding="utf-8"))
        key, pct, size, stamp = entry["identity"]
        video = file.stem
        path = cached_clip(FOLDER, video)
        if not path or key.split(":")[0] != video or scores.get(key) != pct or pct < AUDIO_MIN_PCT:
            continue
        if (path.stat().st_size, path.stat().st_mtime_ns) != (size, stamp):
            continue
        proof = entry["proof"]
        if scores.get(key + ":dovada") not in (None, proof):
            continue
        ready[video] = (key, pct, proof)
    if not ready:
        return
    # Refacem un singur lot peste cea mai recentă versiune a cache-ului, fără a înlocui dovezi noi.
    before = CACHE.read_bytes()
    current = json.loads(before)
    added = 0
    for key, pct, proof in ready.values():
        if current.get(key) == pct and key + ":dovada" not in current:
            current[key + ":dovada"] = proof
            added += 1
    if added:
        with tempfile.TemporaryDirectory(dir=FOLDER) as tmp:
            pending = Path(tmp) / CACHE.name
            pending.write_text(json.dumps(current), encoding="utf-8")
            if CACHE.read_bytes() != before or CACHE.with_suffix(".json.tmp").exists():
                raise RuntimeError("Cache în curs de actualizare. Reia publicarea.")
            pending.replace(CACHE)
    updated = 0
    with closing(sqlite3.connect(DB.as_uri() + "?mode=rw", uri=True, timeout=15)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for data in rows(db):
            if data["youtube_id"] not in ready:
                continue
            key, pct, proof = ready[data["youtube_id"]]
            if data.get("audio_pct") != pct or current.get(key + ":dovada") != proof:
                continue
            if data.get("audio_speed") is not None and data.get("audio_pitch") is not None:
                continue
            if data.get("audio_speed") not in (None, proof["tempo"]) or data.get("audio_pitch") not in (None, proof["pitch"]):
                continue
            data.update(audio_speed=proof["tempo"], audio_pitch=proof["pitch"])
            RadarVideo.model_validate(data)
            db.execute("UPDATE record SET data=?, updated_at=? WHERE kind='radar' AND id=? AND track_id=?",
                       (json.dumps(data), datetime.now(timezone.utc).isoformat(), data["id"], TRACK))
            updated += 1
    print(f"Dovezi verificate {len(ready)}, noi în cache {added}, noi în catalog {updated}", flush=True)


def publish_safely(tries=5):
    """Publică; dacă scoruri.json e scris în același timp de scanare sau de ascultător, reîncearcă, apoi merge mai departe."""
    import time

    for n in range(tries):
        try:
            publish()
            return True
        except (RuntimeError, sqlite3.OperationalError) as e:
            print(f"Publicarea amânată ({e}); reîncerc", flush=True)
            time.sleep(3 + 2 * n)
    return False


def recover():
    ref = reference_file(MASTER)
    tag = score_tag(ref)
    scores = json.loads(CACHE.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as db:
        videos = {v["youtube_id"]: v for v in rows(db)}
        track = db.execute("SELECT data FROM record WHERE kind='track' AND id=?", (TRACK,)).fetchone()
        duration = json.loads(track[0])["duration_sec"]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    keys = [key for key, pct in scores.items() if key.endswith(":" + tag) and pct >= AUDIO_MIN_PCT]
    keys.sort(key=lambda k: -videos.get(k.split(":")[0], {}).get("views", 0))
    print(tag, len(keys), flush=True)
    for i, key in enumerate(keys, 1):
        vid = key.split(":")[0]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", vid):
            continue
        path = cached_clip(FOLDER, vid)
        if not path:
            continue
        target = OUTPUT / (vid + ".json")
        identity = [key, scores[key], path.stat().st_size, path.stat().st_mtime_ns]
        if target.exists() and json.loads(target.read_text())["identity"] == identity:
            continue
        existing = scores.get(key + ":dovada") or {}
        if existing.get("tempo") and existing.get("pitch"):
            if existing.get("ref") == "master" and existing.get("bucata") == 1:
                atomic_json(target, {"identity": identity, "proof": existing})
            continue
        hint = speed(videos.get(vid, {}).get("duration_sec"), duration)
        try:
            match = best_match(ref, path, hint)
        except FingerprintError:
            print("Indisponibil", vid, flush=True)
            continue
        if match.pct != scores[key]:
            print("Scor diferit", vid, scores[key], match.pct, flush=True)
            continue
        proof = {"pitch": match.pitch, "tempo": match.tempo, "ref": "master", "bucata": 1}
        atomic_json(target, {"identity": identity, "proof": proof})
        print(i, vid, match.tempo, match.pitch, flush=True)
        if i % 10 == 0:
            publish_safely(tries=1)


if __name__ == "__main__":
    os.environ["PATH"] = str(ROOT / ".tools/ffmpeg/bin") + os.pathsep + os.environ["PATH"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publica", action="store_true", help="Aplică rezultatele deja măsurate.")
    if not parser.parse_args().publica:
        recover()
    if not publish_safely(tries=10):
        print("Nu am putut publica acum; rulează din nou cu --publica: măsurătorile sunt salvate.", flush=True)
