from multivers_radar import clone

CATALOG = [{"id": "trk_noapte", "title": "Noapte pe A2", "artist": "Artist Demo"}]


def video(title, channel="@cineva", description="", **kw):
    return {"youtube_id": title[:11], "title": title, "channel": channel, "description": description, "views": 10, **kw}


def test_piesa_noua_facuta_cu_ai_e_clona():
    c = clone.assess(video("Artist Demo – Lună pe Dunăre (AI) piesă nouă"), "Artist Demo", CATALOG)
    assert c.verdict == "clona" and c.score == 100 and c.catalog_track_id is None
    assert any("AI" in r for r in c.reasons)


def test_cover_ai_pe_titlu_din_catalog_cu_sunet_strain():
    c = clone.assess(video("Artist Demo - Noapte pe A2 (AI cover)"), "Artist Demo", CATALOG, audio_pct=5)
    assert c.verdict == "clona" and c.catalog_track_id == "trk_noapte"


def test_inregistrarea_reala_nu_e_clona():
    assert clone.assess(video("Artist Demo - Noapte pe A2 AI sped up"), "Artist Demo", CATALOG, audio_pct=92) is None


def test_canalul_artistului_nu_e_clona():
    assert clone.assess(video("Artist Demo - piesă nouă AI", channel="Artist Demo - Topic"), "Artist Demo", CATALOG) is None


def test_fara_numele_artistului_nu_e_clona():
    assert clone.assess(video("Altcineva - piesă AI"), "Artist Demo", CATALOG) is None


def test_leak_fara_ai_e_doar_suspect():
    c = clone.assess(video("Artist Demo — Inimă de neon (nelansată, leak)"), "Artist Demo", CATALOG)
    assert c.verdict == "suspect" and 40 <= c.score < 70


def test_interviul_nu_apare():
    assert clone.assess(video("Artist Demo - interviu la radio"), "Artist Demo", CATALOG) is None


def test_scan_ordonat_dupa_scor():
    vids = [video("Artist Demo — Inimă (leak)", youtube_id="b"), video("Artist Demo – Vară (Suno AI)", youtube_id="a")]
    assert [c.youtube_id for c in clone.scan(vids, "Artist Demo", CATALOG)] == ["a", "b"]
