"""Scoate din aplicație piesele demo („Noapte pe A2” și restul catalogului de test), ca să rămână doar piesele reale.

Șterge din baza API-ului tot ce ține de piesele din packages/contracts/mocks/tracks.json (piesa, variantele,
clipurile, radarul, mina de aur, aprobările, lansarea, job-urile) și mută fișierele lor din stocare într-un folder
de rezervă. Înainte, copiază baza de date alături, deci totul se poate pune la loc.

    python scripts/doar_piese_reale.py            # șterge piesele demo
    python scripts/doar_piese_reale.py --arata    # doar arată ce ar șterge

API-ul nu mai pune datele demo la loc cât timp baza are măcar o piesă (le pune doar într-o bază goală).
"""

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
sys.path[:0] = [str(API), str(ROOT / "packages" / "contracts")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scoate piesele demo; rămân doar piesele reale.")
    parser.add_argument("--arata", action="store_true", help="doar arată ce ar șterge, fără să schimbe nimic")
    args = parser.parse_args(argv)
    os.chdir(API)  # ca API-ul: baza implicită e apps/api/data/multivers.db, iar .env e citit din ../../.env

    from sqlmodel import Session, or_, select

    from app.settings import get_settings
    from app.store import Record, Store
    from multivers_contracts import storage

    demo = {row["track"]["id"]: row["track"]["title"] for row in json.loads((ROOT / "packages/contracts/mocks/tracks.json").read_text(encoding="utf-8"))}
    url = get_settings().database_url
    store = Store(url)
    with Session(store.engine) as s:
        rows = s.exec(select(Record).where(or_(Record.track_id.in_(demo), (Record.kind == "track") & Record.id.in_(demo)))).all()
        kept = s.exec(select(Record).where(Record.kind == "track", Record.id.not_in(demo))).all()
    by_kind: dict[str, int] = {}
    for r in rows:
        by_kind[r.kind] = by_kind.get(r.kind, 0) + 1
    print("Piese demo găsite: " + (", ".join(t for i, t in demo.items() if any(r.kind == "track" and r.id == i for r in rows)) or "niciuna"))
    print("De șters din bază: " + (", ".join(f"{k} {n}" for k, n in sorted(by_kind.items())) or "nimic"))
    print("Rămân: " + (", ".join(r.data.get("title", r.id) for r in kept) or "nicio piesă"))
    client = storage.make_client()
    folders = []
    if isinstance(client, storage.LocalClient):
        base = client.root / storage.bucket_name() / "tracks"
        folders = [base / i for i in demo if (base / i).is_dir()]
        print(f"Fișiere de mutat în rezervă: {len(folders)} foldere ({', '.join(f.name for f in folders) or '-'})")
    if args.arata or not (rows or folders):
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if url.startswith("sqlite:///"):
        db = Path(url.removeprefix("sqlite:///"))
        if db.is_file():
            copy = db.with_name(f"{db.stem}-inainte-de-curatare-{stamp}{db.suffix}")
            shutil.copy2(db, copy)
            print(f"Copie a bazei: {copy}")
    with Session(store.engine) as s:
        for r in s.exec(select(Record).where(or_(Record.track_id.in_(demo), (Record.kind == "track") & Record.id.in_(demo)))).all():
            s.delete(r)
        s.commit()
    if folders:
        backup = ROOT / "data" / f"piese-demo-scoase-{stamp}"
        backup.mkdir(parents=True, exist_ok=True)
        for f in folders:
            shutil.move(str(f), str(backup / f.name))
        print(f"Fișierele demo sunt în {backup}")
    print(f"Gata: am șters {len(rows)} înregistrări demo. Reîncarcă interfața (Ctrl+F5).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
