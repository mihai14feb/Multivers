import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

if __package__:
    from . import recupereaza as radar
else:
    import recupereaza as radar


class RecuperareTest(unittest.TestCase):
    def test_pastreaza_scorul_decizia_si_alte_piese(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            cache = folder / "scoruri.json"
            db = folder / "test.db"
            output = folder / "dovezi"
            output.mkdir()
            catalog = json.loads((radar.ROOT / "docs/echipa/radar/date/rampampam.json").read_text(encoding="utf-8"))
            video = catalog["radar"][0]
            video.update(audio_pct=79.0, status="ignored", audio_speed=None, audio_pitch=None)
            vid = video["youtube_id"]
            key = vid + ":v2:test"
            clip = folder / (vid + ".webm")
            clip.write_bytes(b"test")
            proof = {"tempo": 1.15, "pitch": 1.2, "ref": "master", "bucata": 1}
            entry = {"identity": [key, 79.0, 4, clip.stat().st_mtime_ns], "proof": proof}
            radar.atomic_json(output / (vid + ".json"), entry)
            with closing(sqlite3.connect(db)) as con:
                con.execute("CREATE TABLE record (kind, id, track_id, data, updated_at)")
                for track in (radar.TRACK, "alta"):
                    con.execute("INSERT INTO record VALUES ('radar', ?, ?, ?, NULL)",
                                (video["id"], track, json.dumps(video)))
                con.commit()
                with patch.multiple(radar, CACHE=cache, FOLDER=folder, OUTPUT=output, DB=db):
                    radar.atomic_json(cache, {key: 80.0})
                    radar.publish()
                    self.assertEqual(json.loads(cache.read_text()), {key: 80.0})
                    radar.atomic_json(cache, {key: 79.0, "alta": 42.0})
                    radar.publish()
                    radar.publish()
                    self.assertEqual(json.loads(cache.read_text()), {key: 79.0, "alta": 42.0, key + ":dovada": proof})
                    self.assertEqual(radar.rows(con), [dict(video, audio_speed=1.15, audio_pitch=1.2)])
                    self.assertIsNone(con.execute("SELECT updated_at FROM record WHERE track_id='alta'").fetchone()[0])
