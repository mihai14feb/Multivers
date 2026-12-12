import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

if __package__:
    from . import evaluare
else:
    import evaluare


CATALOG = {
    "track": {"id": "test", "title": "Piesă", "artist": "Artist"},
    "radar": [{"youtube_id": "fara", "title": "Titlu | nou", "match_pct": 100}],
}


class TestEvaluare(unittest.TestCase):
    def test_scopul_scorurilor(self):
        with tempfile.TemporaryDirectory() as tmp:
            cale = Path(tmp) / "scoruri.json"
            cale.write_text(json.dumps({
                "id:v2:master": 0.0, "id:v1:master": 90, "id:v2:alt": 92,
                "indiciu:v2:master": {"pct": 39.9, "tempo": 1.05},
            }), encoding="utf-8")
            self.assertEqual(evaluare.citeste_scoruri(cale, "v2:master"), {"id": 0.0, "indiciu": 39.9})

    def test_acord_praguri_si_cazuri_necomparabile(self):
        scoruri = {"a": 40, "b": 9.9, "c": 0, "d": 10, "e": 39.9, "f": 70, "g": 45}
        verdicte = {
            "a": {"same": True}, "b": {"same": False}, "c": {"same": True, "note": "reverb\n| lung"},
            "d": {"same": True}, "e": {"same": False}, "f": {"same": None}, "fara": {"same": True},
        }
        text = evaluare.raport(CATALOG, scoruri, verdicte, "tag")
        self.assertIn("Acord 2/3 (66,7 %)", text)
        self.assertIn("Dezacorduri — 1", text)
        self.assertIn("clarificate prin ascultare — 2", text)
        self.assertIn("| Confirmată (≥ 40 %) | 1 | 0 | 1 |", text)
        self.assertIn("| Fără scor | 1 | 0 | 0 |", text)
        self.assertIn(r"Titlu \| nou | —", text)
        self.assertIn(r"reverb \| lung", text)

    def test_raport_fara_verdicte_si_dupa_sosirea_lor(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            catalog = folder / "catalog.json"
            scoruri = folder / "scoruri.json"
            verdicte = folder / "verdicte.json"
            raport = folder / "EVALUARE.md"
            catalog.write_text(json.dumps(CATALOG), encoding="utf-8")
            scoruri.write_text('{"id:v2:master": 45}', encoding="utf-8")
            args = ["--catalog", str(catalog), "--tag", "v2:master", "--scoruri", str(scoruri),
                    "--verdicte", str(verdicte), "--raport", str(raport)]
            evaluare.main(args)
            text = raport.read_text(encoding="utf-8")
            self.assertIn("Fișierul de verdicte lipsește", text)
            self.assertIn("Acordul nu poate fi calculat", text)
            verdicte.write_text('{"id": {"same": true}}', encoding="utf-8")
            evaluare.main(args)
            self.assertIn("Acord 1/1", raport.read_text(encoding="utf-8"))

    def test_valoare_falsa_ca_text_nu_devine_verdict(self):
        with self.assertRaises(ValueError):
            evaluare.raport(CATALOG, {"id": 55}, {"id": {"same": "false"}}, "tag")

    def test_scoruri_incomplete_nu_suprascriu_raportul(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            catalog = folder / "catalog.json"
            scoruri = folder / "scoruri.json"
            raport = folder / "EVALUARE.md"
            catalog.write_text(json.dumps(CATALOG), encoding="utf-8")
            scoruri.write_text('{"id:v2:master":', encoding="utf-8")
            raport.write_text("evaluarea anterioară", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as eroare:
                evaluare.main(["--catalog", str(catalog), "--scoruri", str(scoruri),
                               "--verdicte", str(folder / "verdicte.json"), "--raport", str(raport)])
            self.assertEqual(eroare.exception.code, 2)
            self.assertEqual(raport.read_text(encoding="utf-8"), "evaluarea anterioară")


if __name__ == "__main__":
    unittest.main()
