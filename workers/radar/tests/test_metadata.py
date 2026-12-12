from multivers_radar.metadata import (
    duration_score,
    estimate_pct,
    reupload_groups,
    signal_score,
    speed,
    text_score,
    tokens,
)

SONG, ARTIST = "Noapte pe A2", "Artist Demo"


def test_tokens_scot_sufixele_si_diacriticele():
    assert tokens("Noapte pe A2 (Sped Up) – TikTok Version") == ["noapte", "pe", "a2"]
    assert tokens("Șoseaua țării slowed + reverb 1 HOUR") == ["soseaua", "tarii"]


def test_text_score():
    assert text_score("noapte pe a2 nightcore", "", SONG, ARTIST) == 0.8
    assert text_score("Artist Demo - Noapte pe A2 slowed", "", SONG, ARTIST) == 1.0
    assert text_score("Strada Lipscani sped up", "", SONG, ARTIST) == 0.0
    assert 0.6 < text_score("sped up song", "noapte pe a2 de artist demo", SONG, ARTIST) < 0.9


def test_viteza_din_durata():
    assert speed(128, 160) == 1.25
    assert speed(None, 160) is None


def test_durata_confirma_sau_contrazice_tipul():
    assert duration_score("sped_up", 128, 160) == 1.0
    assert duration_score("slowed_reverb", 200, 160) == 1.0
    assert duration_score("sped_up", 200, 160) == 0.0
    assert duration_score("bass_boost", 161, 160) == 1.0
    assert duration_score("sped_up", 3600, 160) == 0.5
    assert duration_score("mashup", 128, 160) == 0.5
    assert duration_score("sped_up", None, 160) == 0.5


def test_semnale():
    desc = "Original: Artist Demo - Noapte pe A2 https://open.spotify.com/track/x"
    assert signal_score(desc, ["noapte pe a2"], "10", SONG, ARTIST) == 1.0
    assert signal_score("", [], "24", SONG, ARTIST) == 0.0
    assert signal_score("https://youtu.be/x", [], "10", SONG, ARTIST) == 0.2


def test_estimare_combinata():
    strong = estimate_pct(
        "sped_up",
        "Artist Demo - Noapte pe A2 (sped up)",
        "https://youtu.be/x Artist Demo",
        ["noapte pe a2"],
        "10",
        128,
        SONG,
        ARTIST,
        160,
    )
    weak = estimate_pct("sped_up", "noapte pe a2 sped up", "", [], "24", 200, SONG, ARTIST, 160)
    assert strong == 100.0
    assert 30 < weak < strong
    assert estimate_pct("sped_up", "Lipscani sped up", "", [], "10", 128, SONG, ARTIST, 160) == 0.0


def test_reurcarile_grupate_dupa_titlu_si_durata():
    items = [
        ("a", "sped_up", "Noapte pe A2 sped up", 128.0),
        ("b", "sped_up", "noapte pe a2 (SPED UP) tiktok", 129.5),
        ("c", "sped_up", "Noapte pe A2 sped up", 140.0),
        ("d", "slowed_reverb", "Noapte pe A2 slowed", 128.0),
        ("e", "sped_up", "Artist Demo noapte pe a2 lyrics remix 2026", 128.0),
    ]
    assert reupload_groups(items) == [["a", "b"], ["c"], ["d"], ["e"]]
