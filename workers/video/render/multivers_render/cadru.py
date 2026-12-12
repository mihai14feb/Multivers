"""Corecția omului pentru cadrul unui clip: unde să stea mijlocul cadrului 9:16 pe filmare.

    python -m multivers_render.cadru trk_noapte clp_noapte_1                  # ce cadru are clipul acum
    python -m multivers_render.cadru trk_noapte clp_noapte_1 --centru 0.7     # 0 = stânga, 1 = dreapta; se blochează
    python -m multivers_render.cadru trk_noapte clp_noapte_1 --deblocheaza    # înapoi la alegerea pe dovezi

Corecția se scrie lângă clip, în stocare (`…/clips/<id>.plan.json`), și se aplică la următoarea randare a clipului
(în aplicație: „Salvează” în editorul clipului). Contractul nu are încă un câmp pentru cadru, de aceea e o comandă.
"""

from __future__ import annotations

import argparse
import json
import sys

from multivers_contracts.storage import bucket_name, make_client, put_bytes

from .worker import PLAN_VERSION, plan_key, read_plan


def run(argv: list[str] | None = None, store=None, bucket: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m multivers_render.cadru", description="Cadrul 9:16 al unui clip.")
    parser.add_argument("track_id")
    parser.add_argument("clip_id")
    parser.add_argument("--centru", type=float, help="mijlocul cadrului pe filmare: 0 = stânga, 1 = dreapta")
    parser.add_argument("--deblocheaza", action="store_true", help="renunță la corecție; cadrul se alege iar pe dovezi")
    args = parser.parse_args(argv)
    if args.centru is not None and not 0 <= args.centru <= 1:
        print("Centrul e un număr între 0 (stânga) și 1 (dreapta), de exemplu 0.7.", file=sys.stderr)
        return 2
    store, bucket = store or make_client(), bucket or bucket_name()
    key = plan_key(args.track_id, args.clip_id)
    plan = read_plan(store, bucket, key)
    if args.centru is None and not args.deblocheaza:
        if not plan:
            print("Clipul nu are încă un plan salvat. Apare după prima randare cu versiunea aceasta.")
            return 0
        crop = plan.get("crop") or {}
        print(f"Stare: {plan.get('status')}. Cadru: {crop.get('status')} ({crop.get('source')}), centru {crop.get('center', 0.5):.3f}, "
              f"origine x = {crop.get('origin_x')}. Blocat de om: {'da' if plan.get('locks', {}).get('crop') else 'nu'}.")
        return 0
    plan = {**plan, "schema_version": PLAN_VERSION}
    if args.deblocheaza:
        plan["locks"] = {"crop": False}
        plan.pop("manual_center", None)
        message = "Corecția a fost scoasă. La următoarea randare, cadrul se alege pe dovezi."
    else:
        plan["locks"], plan["manual_center"] = {"crop": True}, args.centru
        plan["footage"] = None  # corecția ține de clip, oricare ar fi filmarea
        message = f"Centrul {args.centru:.3f} e blocat. Se aplică la următoarea randare a clipului."
    put_bytes(store, bucket, key, json.dumps(plan, ensure_ascii=False).encode("utf-8"), "application/json")
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
