"""Pune în baza locală a API-ului lista reală a radarului pentru „Rampampam” (Minelli), luată de pe laptopul de demo.

Pentru cine lucrează la radar pe alt calculator, fără cheia YouTube: după ce rulezi scriptul, ecranele Radar,
Acasă și Mina de aur arată sutele de videouri reale, cu dovada lor (audio_pct, has_clip, durata).

    python scripts/radar_date_reale.py            # încarcă piesa (dacă lipsește) și lista radarului
    python scripts/radar_date_reale.py --arata    # doar spune ce ar încărca

Datele sunt în docs/echipa/radar/date/rampampam.json. Piesa vine fără master: se văd lista și cifrele, nu se
pot genera variante și nu se poate asculta originalul. Bucățile de 30 s (has_clip) sunt doar pe laptopul de demo.
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
DATA = ROOT / "docs" / "echipa" / "radar" / "date" / "rampampam.json"
sys.path[:0] = [str(API), str(ROOT / "packages" / "contracts")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Încarcă lista reală a radarului în baza locală.")
    parser.add_argument("--arata", action="store_true", help="doar arată ce ar încărca")
    parser.add_argument("--fisier", type=Path, default=DATA)
    args = parser.parse_args(argv)
    os.chdir(API)  # ca API-ul: baza implicită e apps/api/data/multivers.db

    from app.settings import get_settings
    from app.store import Store
    from multivers_contracts import RadarVideo, Track

    data = json.loads(args.fisier.read_text(encoding="utf-8"))
    track = Track.model_validate(data["track"])
    videos = [RadarVideo.model_validate(v) for v in data["radar"]]
    heard = [v for v in videos if v.audio_pct is not None]
    print(f"{track.artist} – {track.title}: {len(videos)} videouri, {len(heard)} ascultate, "
          f"{sum(v.audio_pct >= 40 for v in heard)} confirmate după sunet")
    if args.arata:
        return 0
    store = Store(get_settings().database_url)
    if store.get("track", track.id, Track) is None:
        store.put("track", track)
        print(f"Am adăugat piesa {track.id} (fără master).")
    for v in videos:
        store.put("radar", v)
    print(f"Am pus {len(videos)} videouri în radar. Deschide /radar?piesa={track.id}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
