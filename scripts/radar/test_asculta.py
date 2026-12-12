import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

if __package__:
    from .asculta import Sesiune, aplicatie, imparte
else:
    from asculta import Sesiune, aplicatie, imparte


class AscultareTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        scores = {f"{i:011d}": n for i, n in enumerate([10, 39, 5, 0] + [40] * 24)}
        for key in scores:
            (folder / f"{key}.webm").write_bytes(b"0123456789")
        lots = imparte({"radar": []}, scores, folder, 2)
        self.session = Sesiune(lots, folder, folder / "test.flac", folder / "decizii.json")
        self.client = TestClient(aplicatie(self.session))
        self.key = next(iter(self.session.chei))
        self.item = lots[0][0]["id"]

    def test_partition(self):
        left, right = self.session.loturi
        self.assertEqual(len(left) + len(right), 24)
        self.assertEqual(len({row["id"] for row in left + right}), 24)
        for lot in (left, right):
            self.assertEqual([item["group"] for item in lot], ["incert", "respins"] + ["control"] * 10)

    def test_audio_range_and_access(self):
        self.assertEqual(self.client.get("/api/coada").status_code, 403)
        self.assertEqual(self.client.get("/lot/" + self.key).status_code, 200)
        other = self.session.loturi[1][0]["id"]
        self.assertEqual(self.client.get("/audio/" + other).status_code, 404)
        response = self.client.get("/audio/" + self.item, headers={"Range": "bytes=3-5"})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, b"345")

    def test_local(self):
        client = TestClient(aplicatie(self.session, "testserver"))
        self.assertEqual(client.get("/api/coada").json()["pc"], 1)
        self.assertEqual(client.get("/", headers={"Host": "invalid"}).status_code, 403)
        self.assertEqual(client.get("/", headers={"Origin": "http://invalid"}).status_code, 403)

    def test_save_retry_and_conflict(self):
        self.client.get("/lot/" + self.key)
        payload = {"id": self.item, "same": True, "type": "sped_up", "note": "ritm accelerat"}
        def save():
            return self.client.post("/api/verdict", json=payload)

        first = save().json()["verdict"]
        self.assertEqual(first["by"], "om-pc-1")
        self.assertEqual(save().status_code, 200)
        payload.update(same=None, type="altceva")
        self.assertEqual(save().status_code, 409)
        self.assertEqual(self.session.citeste()[self.item], first)
        payload["previous"] = first
        self.assertEqual(save().status_code, 200)
        self.assertIsNone(self.session.citeste()[self.item]["same"])
