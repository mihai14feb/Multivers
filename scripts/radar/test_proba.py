import unittest

if __package__:
    from .proba import Match, Proba, erori, rand
else:
    from proba import Match, Proba, erori, rand


class TestProba(unittest.TestCase):
    def test_erori_relative_la_factorii_aplicati(self):
        proba = Proba("Încetinire", 0, 0.8, 0.8)
        tempo, centi = erori(proba, Match(pct=45, pitch=0.8 * 2 ** (-1 / 12), tempo=0.88))
        self.assertAlmostEqual(tempo, 10)
        self.assertAlmostEqual(centi, 100)

    def test_inaltime_separata_de_tempo(self):
        proba = Proba("Ton ridicat", 0, 1, 1.25)
        self.assertIn("asetrate=60000,aresample=48000,atempo=0.800000000", proba.filtre())
        self.assertNotIn("atempo", Proba("Accelerare", 0, 1.25, 1.25).filtre())

    def test_verdict_la_praguri(self):
        proba = Proba("Recodare", 0, 1, 1)
        for scor, verdict in [(9.9, "respins"), (10, "incert"), (39.9, "incert"), (40, "confirmat")]:
            with self.subTest(scor=scor):
                self.assertIn(f"| {verdict} |", rand(proba, Match(scor, 1, 1), 0.2))


if __name__ == "__main__":
    unittest.main()
