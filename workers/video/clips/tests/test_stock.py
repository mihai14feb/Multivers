"""Rezerva Pixabay, pe răspunsuri simulate după https://pixabay.com/api/docs/ (Search Videos)."""

import json
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

from multivers_clips import Stock, query_for
from multivers_clips.stock import pick_rendition, rank_hits

KEY = "cheie-de-test-123"


def rendition(w, h, size, tag):
    return {"url": f"https://cdn.pixabay.com/video/{tag}_{w}.mp4", "width": w, "height": h, "size": size,
            "thumbnail": f"https://cdn.pixabay.com/video/{tag}_{w}.jpg"}


def hit(id_, duration=20, portrait=False, user="Autor"):
    if portrait:
        videos = {"large": rendition(2160, 3840, 50_000_000, id_), "medium": rendition(1080, 1920, 12_000_000, id_),
                  "small": rendition(720, 1280, 4_000_000, id_), "tiny": rendition(540, 960, 2_000_000, id_)}
    else:
        videos = {"large": rendition(3840, 2160, 40_000_000, id_), "medium": rendition(1920, 1080, 9_000_000, id_),
                  "small": rendition(1280, 720, 3_000_000, id_), "tiny": rendition(960, 540, 1_000_000, id_)}
    return {"id": id_, "pageURL": f"https://pixabay.com/videos/id-{id_}/", "type": "film", "tags": "night, city",
            "duration": duration, "videos": videos, "user_id": 7, "user": user}


class Fake:
    def __init__(self, hits=None, fail=None):
        self.hits, self.fail = hits or [], fail
        self.json_calls, self.file_calls = [], []

    def fetch_json(self, url):
        self.json_calls.append(url)
        if self.fail:
            raise self.fail
        return {"total": len(self.hits), "totalHits": len(self.hits), "hits": self.hits}

    def fetch_file(self, url, dst: Path):
        self.file_calls.append(url)
        dst.write_bytes(b"\x00\x00\x00\x18ftypmp42" + url.encode())


def stock(tmp_path, fake, key=KEY, clock=lambda: 1000.0):
    return Stock(tmp_path / "stoc", key=key, fetch_json=fake.fetch_json, fetch_file=fake.fetch_file, clock=clock)


def test_cererea_are_parametrii_din_documentatie(tmp_path):
    fake = Fake([hit(1)])
    stock(tmp_path, fake).search("night city rain")
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(fake.json_calls[0]).query)
    assert fake.json_calls[0].startswith("https://pixabay.com/api/videos/?")
    assert q["key"] == [KEY] and q["q"] == ["night city rain"] and q["safesearch"] == ["true"]
    assert 3 <= int(q["per_page"][0]) <= 200


def test_cautarea_se_pastreaza_24_de_ore(tmp_path):
    fake, now = Fake([hit(1)]), [1000.0]
    s = stock(tmp_path, fake, clock=lambda: now[0])
    s.search("q"); s.search("q")
    assert len(fake.json_calls) == 1
    now[0] += 24 * 3600 + 1
    s.search("q")
    assert len(fake.json_calls) == 2


def test_alege_varianta_mica_dar_destul_de_clara():
    # orizontal 1920x1080: tăiat la 9:16 rămân 1080 de linii -> medium e destul; large e inutil de mare
    assert pick_rendition(hit(1)["videos"])["name"] == "medium"
    # vertical: small (720x1280) dă 1280 de linii, cel mai mic care trece de 1080
    assert pick_rendition(hit(2, portrait=True)["videos"])["name"] == "small"


def test_sare_peste_variantele_prea_mari_sau_goale():
    videos = {"large": {"url": "", "width": 0, "height": 0, "size": 0},
              "medium": rendition(1920, 1080, 90_000_000, "x"), "small": rendition(1280, 720, 3_000_000, "x")}
    assert pick_rendition(videos)["name"] == "small"  # cea mai clară sub limită, chiar dacă sub 1080 de linii


def test_filmarile_verticale_primele_si_cele_scurte_sarite():
    ranked = rank_hits([hit(1), hit(2, duration=5), hit(3, portrait=True)], min_sec=15)
    assert [h["id"] for h in ranked] == [3, 1]


def test_gaseste_descarca_si_pastreaza_autorul(tmp_path):
    fake = Fake([hit(42, user="Coverr-Free-Footage")])
    clip, note = stock(tmp_path, fake).find("slowed_reverb", "clp_1", 15)
    assert note is None
    assert clip.provider == "pixabay" and clip.author == "Coverr-Free-Footage"
    assert clip.url == "https://pixabay.com/videos/id-42/" and clip.path.is_file()
    assert "night" in urllib.parse.parse_qs(urllib.parse.urlsplit(fake.json_calls[0]).query)["q"][0]


def test_aceeasi_filmare_pentru_acelasi_clip_si_nu_se_descarca_de_doua_ori(tmp_path):
    fake = Fake([hit(i) for i in range(1, 8)])
    s = stock(tmp_path, fake)
    a, _ = s.find("sped_up", "clp_a", 15)
    b, _ = s.find("sped_up", "clp_a", 15)
    assert a == b and len(fake.file_calls) == 1


def test_cu_rezerva_descarcata_clipurile_difera_si_nu_se_mai_descarca_nimic(tmp_path):
    fake = Fake([hit(i) for i in range(1, 8)])
    s = stock(tmp_path, fake)
    ready = s.prefetch()
    assert all(n == 3 for n in ready.values()) and len(ready) == 6
    before = len(fake.file_calls)
    chosen = {s.find("sped_up", f"clp_{i}", 15)[0].path for i in range(12)}
    assert len(chosen) == 3  # cele 3 propuse, împărțite între clipuri
    assert len(fake.file_calls) == before


def test_la_demo_se_ia_filmarea_descarcata_nu_alta_noua(tmp_path):
    fake = Fake([hit(i) for i in range(1, 8)])
    s = stock(tmp_path, fake)
    s.prefetch(per_variant=1)  # doar prima propusă e pe disc
    before = len(fake.file_calls)
    clips = {s.find("sped_up", f"clp_{i}", 15)[0].path for i in range(10)}
    assert len(fake.file_calls) == before and len(clips) == 1


def test_fara_net_rezerva_ramane_pe_varianta_ei(tmp_path):
    online = stock(tmp_path, Fake([hit(1)], ))
    online.find("slowed_reverb", "clp_1", 15)
    online2 = stock(tmp_path, Fake([hit(2)]))
    online2.find("bass_boost", "clp_1", 15)
    offline = stock(tmp_path, Fake(fail=OSError("no route")), clock=lambda: 1000.0 + 25 * 3600)
    clip, _ = offline.find("bass_boost", "clp_9", 15)
    assert clip.file_name.startswith("pixabay_2_")


def test_propunerile_pentru_alegere(tmp_path):
    s = stock(tmp_path, Fake([hit(9, user="Ana"), hit(3, portrait=True), hit(4, duration=4)]))
    got = s.candidates("slowed_reverb", min_sec=10)
    assert [c["id"] for c in got] == [3, 9]
    assert got[0]["source_file"] == "pixabay_3_small.mp4" and got[0]["cached"] is False
    assert got[1]["author"] == "Ana" and got[1]["thumbnail"].endswith(".jpg")


def test_filmarea_aleasa_de_om(tmp_path):
    fake = Fake([hit(9, user="Ana")])
    s = stock(tmp_path, fake)
    clip = s.by_source_file("pixabay_9_medium.mp4")
    assert clip.author == "Ana" and "id=9" in fake.json_calls[-1]
    assert s.by_source_file("pixabay_9_medium.mp4").path == clip.path and len(fake.file_calls) == 1  # din cache
    assert s.by_source_file("filmarea_mea.mp4") is None and s.by_source_file(None) is None


def test_fara_cheie_foloseste_ce_e_descarcat(tmp_path):
    online = stock(tmp_path, Fake([hit(5)]))
    first, _ = online.find("bass_boost", "clp_1", 15)
    offline = stock(tmp_path, Fake(), key="")
    offline.key = None
    clip, note = offline.find("acapella", "clp_2", 15)
    assert clip is not None and clip.path == first.path and clip.author == "Autor"
    assert "PIXABAY_API_KEY" in note


def test_fara_net_si_fara_nimic_descarcat_intoarce_none(tmp_path):
    clip, note = stock(tmp_path, Fake(fail=OSError("no route"))).find("mashup", "clp_1", 15)
    assert clip is None and "nu răspunde" in note


def test_cheia_nu_apare_in_mesajele_de_eroare(tmp_path):
    err = urllib.error.HTTPError(f"https://pixabay.com/api/videos/?key={KEY}", 400, f"[ERROR 400] key {KEY}", {}, None)
    _, note = stock(tmp_path, Fake(fail=err)).find("mashup", "clp_1", 15)
    assert KEY not in note and "400" in note and "PIXABAY_API_KEY" in note
    _, note = stock(tmp_path, Fake(fail=OSError(f"failed for key={KEY}"))).find("mashup", "clp_1", 15)
    assert KEY not in note


def test_fiecare_varianta_are_o_cautare():
    from multivers_contracts.enums import VariantType

    assert all(query_for(t) for t in VariantType)
    assert query_for("necunoscut") == query_for("altceva")
