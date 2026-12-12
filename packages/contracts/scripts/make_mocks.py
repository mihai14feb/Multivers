"""Scrie datele de test din mocks/, construite prin modele (deci mereu valide).

Aceleași piese și cifre ca în ecranele din canvas. Rulare, din rădăcina repo-ului:
    python packages/contracts/scripts/make_mocks.py
"""

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from multivers_contracts import (  # noqa: E402
    DEFAULT_PARAMS,
    Approval,
    ApprovalItem,
    ChecklistItem,
    Clip,
    ClipLicense,
    DemandBar,
    GoldmineItem,
    Hook,
    Job,
    JobEvent,
    MashupFit,
    RadarVideo,
    Release,
    ReleaseItem,
    Track,
    TrackListItem,
    Variant,
    VariantBrief,
    VariantParams,
)

OUT = ROOT / "mocks"
NOW = datetime(2026, 12, 12, 14, 20, tzinfo=timezone.utc)


def t(hours_ago: float = 0) -> datetime:
    return NOW - timedelta(hours=hours_ago)


def dump(name: str, data) -> None:
    if isinstance(data, list):
        payload = [d.model_dump(mode="json") for d in data]
    else:
        payload = data.model_dump(mode="json")
    (OUT / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- piese
TRACKS = [
    # id, titlu, data, bpm, tonalitate, durată, isrc
    ("trk_noapte", "Noapte pe A2", date(2026, 2, 14), 128, "Fa minor", 192, "RO-A12-26-00417"),
    ("trk_bucuresti", "Bucureștiul meu", date(2026, 10, 3), 122, "Sol major", 201, "RO-A12-26-00502"),
    ("trk_vara", "Vară fără tine", date(2025, 6, 20), 124, "La♭ major", 208, "RO-A12-25-00311"),
    ("trk_lipscani", "Strada Lipscani", date(2025, 6, 20), 118, "Fa minor", 228, "RO-A12-25-00314"),
    ("trk_tura", "Ultima tură", date(2024, 9, 12), 126, "Do minor", 187, "RO-A12-24-00188"),
    ("trk_neon", "Neon pe Dâmbovița", date(2023, 4, 7), 100, "Mi major", 214, "RO-A12-23-00076"),
]


def track(row, index: int = 0) -> Track:
    tid, title, released, bpm, key, dur, isrc = row
    return Track(
        id=tid, title=title, artist="Artist Demo", isrc=isrc, released_on=released, bpm=bpm, key=key,
        duration_sec=dur, master_key=f"tracks/{tid}/master.wav", created_at=t(400), updated_at=t(1 + index * 6),
    )


TITLES = {
    "sped_up": "Sped Up", "slowed_reverb": "Slowed + Reverb", "bass_boost": "Bass Boosted",
    "acapella": "Acapella", "karaoke": "Karaoke",
}

# varianta: (stare, aprobare) pentru catalog
CATALOG = {
    "trk_noapte": {"sped_up": ("ready", "approved"), "slowed_reverb": ("ready", "pending"), "bass_boost": ("ready", "approved"),
                   "acapella": ("ready", "approved"), "karaoke": ("processing", "pending")},
    "trk_bucuresti": {"sped_up": ("processing", "pending"), "slowed_reverb": ("processing", "pending"), "bass_boost": ("queued", "pending")},
    "trk_vara": {v: ("ready", "approved") for v in ["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke"]},
    "trk_lipscani": {},
    "trk_tura": {"sped_up": ("ready", "approved"), "slowed_reverb": ("ready", "approved")},
    "trk_neon": {},
}
COUNTS = {"trk_noapte": (12, 5), "trk_bucuresti": (0, 9), "trk_vara": (18, 2), "trk_lipscani": (0, 14), "trk_tura": (6, 0), "trk_neon": (0, 8)}

# --------------------------------------------------------------------------- variantele piesei „Noapte pe A2”
VARIANT_FACTS = {  # bpm, lufs, durată, isrc
    "sped_up": (154, -14.0, 166, "RO-A12-26-00418"),
    "slowed_reverb": (104, -14.0, 221, "RO-A12-26-00419"),
    "bass_boost": (128, -14.0, 192, "RO-A12-26-00420"),
    "acapella": (128, -14.0, 192, "RO-A12-26-00421"),
    "karaoke": (128, None, 192, None),
}


def variants_noapte() -> list[Variant]:
    out = []
    for vtype, (status, approval) in CATALOG["trk_noapte"].items():
        bpm, lufs, dur, isrc = VARIANT_FACTS[vtype]
        ready = status == "ready"
        out.append(Variant(
            id=f"var_noapte_{vtype}", track_id="trk_noapte", type=vtype, params=DEFAULT_PARAMS[vtype],
            status=status, approval=approval, isrc=isrc, title_at_distributor=f"Noapte pe A2 ({TITLES[vtype]})",
            audio_key=f"tracks/trk_noapte/variants/{vtype}.wav" if ready else None,
            bpm=bpm, lufs=lufs if ready else None, duration_sec=dur, created_at=t(3),
        ))
    return out


def clips_noapte() -> list[Clip]:
    rows = [
        ("clp_noapte_1", "slowed_reverb", "hook_mare", [("ro", "când pui piesa pe repeat la 3 noaptea"), ("en", "when it's 3am and this is on repeat")],
         "varianta slowed e aici · link în bio", "artist", "clip_artist_04.mp4", 7, "ready", "pending"),
        ("clp_noapte_2", "sped_up", "versuri_pe_ecran", [("ro", "pentru drumul spre mare cu geamurile jos")],
         "sped up, cum ați cerut", "artist", "clip_artist_01.mp4", 48, "ready", "approved"),
        ("clp_noapte_3", "bass_boost", "hook_mare", [("en", "turn it up until the car shakes")],
         "bass boosted, official", "pexels", "pexels_3818213.mp4", 62, "ready", "approved"),
        ("clp_noapte_4", "acapella", "inainte_dupa", [("en", "just the voice. no beat.")],
         "acapella oficială", "artist", "clip_artist_07.mp4", 30, "processing", "pending"),
    ]
    out = []
    for cid, vtype, tpl, hooks, cta, source, file, start, status, approval in rows:
        ready = status == "ready"
        out.append(Clip(
            id=cid, track_id="trk_noapte", variant_id=f"var_noapte_{vtype}", template_style=tpl,
            hooks=[Hook(lang=lang, text=text) for lang, text in hooks], caption_cta=cta, source=source, source_file=file,
            license=ClipLicense(provider="pexels", author="Autor Pexels", url="https://www.pexels.com/") if source == "pexels" else ClipLicense(provider="artist"),
            start_sec=start, duration_sec=15, status=status, approval=approval,
            video_key=f"tracks/trk_noapte/clips/{cid}.mp4" if ready else None,
            thumb_key=f"tracks/trk_noapte/clips/{cid}.jpg" if ready else None,
        ))
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    tracks = [track(r, i) for i, r in enumerate(TRACKS)]
    dump("tracks.json", [
        TrackListItem(
            track=tr,
            variants=[VariantBrief(type=v, status=s, approval=a) for v, (s, a) in CATALOG[tr.id].items()],
            clips_count=COUNTS[tr.id][0], unofficial_count=COUNTS[tr.id][1],
        )
        for tr in tracks
    ])
    dump("track_noapte.json", tracks[0])
    dump("variants_noapte.json", variants_noapte())
    dump("clips_noapte.json", clips_noapte())

    dump("job_karaoke.json", Job(
        id="job_karaoke", kind="variant", status="running", step="Mastering la −14 LUFS", progress=64,
        track_id="trk_noapte", target_id="var_noapte_karaoke", created_at=t(0.2), updated_at=t(0.01),
    ))
    steps = [("Separare piste", 0, 30), ("Sincronizare versuri", 30, 45), ("Mastering la −14 LUFS", 45, 70),
             ("Clip UGC 9:16", 70, 98), ("Semnătură ML-DSA-65", 98, 100)]
    events = [JobEvent(job_id="job_karaoke", status="queued", progress=0)]
    for step, start, end in steps:
        for p in range(start, end + 1, 10 if end - start > 10 else max(1, end - start)):
            events.append(JobEvent(job_id="job_karaoke", status="running", step=step, progress=p))
    events.append(JobEvent(job_id="job_karaoke", status="done", step="Gata", progress=100))
    dump("job_events.json", events)

    dump("approval.json", Approval(
        token="apv_7f3ac912d4e84b1f", track_id="trk_noapte", track_title="Noapte pe A2", requested_by="Manager label",
        items=[
            ApprovalItem(variant_id="var_noapte_sped_up", variant_type="sped_up", decision="approved", decided_at=t(0.5)),
            ApprovalItem(variant_id="var_noapte_slowed_reverb", variant_type="slowed_reverb"),
            ApprovalItem(variant_id="var_noapte_bass_boost", variant_type="bass_boost", decision="approved", decided_at=t(0.5)),
            ApprovalItem(variant_id="var_noapte_acapella", variant_type="acapella", decision="approved", decided_at=t(0.5)),
        ],
        requested_at=t(0.2), expires_at=t(-24 * 7),
    ))

    radar_rows = [
        ("Noapte pe A2 (sped up) – tiktok version", "fastvibes.ro", "trk_noapte", "sped_up", 98, 1284302, 48, "claimed", 182000),
        ("noapte pe a2 slowed + reverb 1 HOUR", "lofi.bucuresti", "trk_noapte", "slowed_reverb", 96, 842117, 72, "new", 42100),
        ("strada lipscani sped up", "speedsongs", "trk_lipscani", "sped_up", 95, 1102480, 96, "new", 310000),
        ("Noapte pe A2 – Bass Boosted", "basshouse.ro", "trk_noapte", "bass_boost", 91, 213940, 120, "new", 25300),
        ("NOAPTE PE A2 nightcore", "nightcore.est", "trk_noapte", "sped_up", 88, 97551, 168, "partner", 8900),
        ("Neon pe Dâmbovița slowed + reverb", "noptialbe", "trk_neon", "slowed_reverb", 86, 640208, 336, "new", 51000),
    ]
    dump("radar.json", [
        RadarVideo(
            id=f"rdr_{i + 1}", track_id=tid, youtube_id=f"demo{i + 1:07d}", url=f"https://www.youtube.com/watch?v=demo{i + 1:07d}",
            title=title, channel=f"@{ch}", channel_subscribers=subs, variant_type=vtype, match_pct=match, views=views,
            found_at=t(hours), status=status,
        )
        for i, (title, ch, tid, vtype, match, views, hours, status, subs) in enumerate(radar_rows)
    ])

    gm = [
        ("trk_lipscani", "Strada Lipscani", "album Neon · 2025", 3_200_000, 34, "sped_up", 0, 14, 6,
         [("sped_up", 1_900_000), ("slowed_reverb", 820_000), ("bass_boost", 290_000), ("karaoke", 180_000)]),
        ("trk_neon", "Neon pe Dâmbovița", "single · 2023", 1_400_000, 12, "slowed_reverb", 0, 8, 5,
         [("slowed_reverb", 900_000), ("sped_up", 380_000), ("bass_boost", 120_000)]),
        ("trk_noapte", "Noapte pe A2", "single · 2026", 980_000, 51, "slowed_reverb", 4, 5, 5,
         [("slowed_reverb", 520_000), ("sped_up", 310_000), ("bass_boost", 150_000)]),
        ("trk_tura", "Ultima tură", "single · 2024", 410_000, -8, "bass_boost", 2, 3, 3,
         [("bass_boost", 260_000), ("sped_up", 150_000)]),
        ("trk_vara", "Vară fără tine", "album Neon · 2025", 120_000, 3, "karaoke", 5, 2, 2,
         [("karaoke", 90_000), ("sped_up", 30_000)]),
    ]
    dump("goldmine.json", [
        GoldmineItem(track_id=tid, title=title, subtitle=sub, unofficial_views=views, trend_pct=trend, top_variant=top,
                     official_variants=off, videos_count=vids, channels_count=chans,
                     demand=[DemandBar(variant_type=v, views=n) for v, n in demand])
        for tid, title, sub, views, trend, top, off, vids, chans, demand in gm
    ])

    items = [
        ReleaseItem(variant_id=v.id, variant_type=v.type, title_at_distributor=v.title_at_distributor, isrc=v.isrc,
                    content_id=v.type != "acapella", canvas_clip_id={"sped_up": "clp_noapte_2", "slowed_reverb": "clp_noapte_1"}.get(v.type),
                    approval=v.approval)
        for v in variants_noapte() if v.isrc
    ]
    dump("release_noapte.json", Release(
        id="rel_noapte", track_id="trk_noapte", items=items, release_date=date(2026, 12, 18), release_time="00:00",
        distributor=None, status="draft",
        checklist=[
            ChecklistItem(key="isrc", label="ISRC pentru fiecare variantă", done=True, detail="4 / 4"),
            ChecklistItem(key="cover", label="Copertă 3000 × 3000 px", done=True, detail="gata"),
            ChecklistItem(key="canvas", label="Spotify Canvas din clipuri", done=True, detail="2 clipuri"),
            ChecklistItem(key="content_id", label="Content ID pornit", done=True, detail="3 / 4"),
            ChecklistItem(key="approval", label="Aprobarea artistului", done=False, detail="3 / 4"),
            ChecklistItem(key="manifest", label="Manifest semnat (ML-DSA)", done=False, detail="după aprobare"),
        ],
    ))

    dump("mashup_fits.json", [
        MashupFit(track_a_id="trk_noapte", track_b_id=b, score_pct=s, target_bpm=128, b_tempo_change_pct=chg, key_a="Fa minor", key_b=k, keys_compatible=ok)
        for b, s, chg, k, ok in [
            ("trk_vara", 94, 3.2, "La♭ major", True), ("trk_tura", 81, 1.6, "Do minor", True),
            ("trk_lipscani", 72, 8.5, "Fa minor", True), ("trk_neon", 41, 28.0, "Mi major", False),
        ]
    ])
    print("date de test scrise în", OUT)


if __name__ == "__main__":
    main()
