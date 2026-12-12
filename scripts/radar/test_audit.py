import unittest

if __package__:
    from . import audit
else:
    import audit


def video(key, score, views=100, **values):
    row = {
        "track_id": "test", "youtube_id": key * 11, "title": "Artist | Piesa",
        "channel": "Fani", "found_at": "2026-12-12T12:00:00Z", "status": "new",
        "variant_type": "sped_up", "views": views, "audio_pct": score, "match_pct": 100,
    }
    return {**row, **values}


def export(*rows):
    return {"track": {"id": "test", "artist": "Artist", "title": "Piesa", "duration_sec": 210},
            "radar": rows, "exported_at": "2026-12-12T14:00:00Z"}


class AuditTest(unittest.TestCase):
    def test_praguri_si_absenta_scorului_audio(self):
        scores = [None, 0, 9.9, 10, 39.9, 40]
        self.assertEqual([audit.category(video("a", s)) for s in scores], [
            audit.UNHEARD, audit.REJECTED, audit.REJECTED, audit.UNCERTAIN, audit.UNCERTAIN, audit.CONFIRMED,
        ])
        self.assertEqual(audit.category(video("b", 0, audio_judge="listener")), audit.CONFIRMED)
        self.assertEqual(audit.category(video("c", 100, status="ignored")), audit.IGNORED)

    def test_un_id_un_singur_rand_fara_suprascrierea_scorului(self):
        latest = video("a", 39, found_at="2026-12-12T13:00:00Z")
        data = export(latest, video("a", 80), video("b", None))
        rows = audit.reconcile(data, {"a" * 11: 90, "b" * 11: 0, "x" * 11: 100})
        self.assertEqual([row["audio_pct"] for row in rows], [39, 0])
        self.assertIsNone(data["radar"][2]["audio_pct"])

    def test_totalul_si_impactul_exclud_originalele_candidatii_si_ignoratele(self):
        data = export(
            video("a", 80, 600), video("b", 40, 400), video("c", None, 3000),
            video("d", 100, 8000, variant_type="original"), video("e", 100, 10000, status="ignored"),
        )
        report = audit.report(data, {}, "test")
        self.assertIn("2 încărcări etichetate ca variante au 1.000 vizualizări", report)
        self.assertIn("60,0 %", report)
        self.assertIn("Fără ea rămân 400", report)
        self.assertIn(r"Artist \| Piesa", report)
        self.assertNotIn("youtu.be/eeeeeeeeeee", report)

    def test_amprenta_nu_dovedeste_tipul(self):
        rows = [video("a", 93, title="Piesa (Lyrics)", variant_type="karaoke"),
                video("b", 54, duration_sec=240), video("c", 53, duration_sec=175)]
        result = audit.report(export(*rows), {}, "test")
        self.assertIn("3 potriviri audio", result)
        self.assertIn("2 etichete de controlat", result)
        self.assertIn("vocea principală", result)

    def test_lot_fara_confirmari(self):
        result = audit.report(export(video("a", None, 50, title="Alt Artist - Alt cântec")), {}, "test")
        self.assertIn("0 încărcări", result)
        self.assertIn("Titlul piesei lipsește", result)


if __name__ == "__main__":
    unittest.main()
