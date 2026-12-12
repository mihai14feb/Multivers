"""Verifică rapid că merg API-ul, Redis, Claude și un worker care ascultă coada radar.

Pornește o scanare radar pentru piesa demo („Noapte pe A2”) și așteaptă să se termine.
Nu strică nimic: rezultatele radar păstrează deciziile deja luate (revendicat, partener).

    python scripts/verifica.py                  # API-ul de pe acest calculator
    python scripts/verifica.py --api http://192.168.1.20:8000
Pe Windows: dublu-click pe scripts\\windows\\verifica.cmd.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request


def cere(api: str, metoda: str, cale: str) -> dict | list:
    req = urllib.request.Request(api + cale, method=metoda, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Verifică API-ul și worker-ele Multivers.")
    p.add_argument("--api", default="http://127.0.0.1:8000")
    p.add_argument("--piesa", default="trk_noapte", help="Piesa pe care se face scanarea radar de test.")
    p.add_argument("--asteapta", type=int, default=60, help="Câte secunde aștept job-ul.")
    a = p.parse_args()
    api = a.api.rstrip("/")

    try:
        h = cere(api, "GET", "/health")
    except (urllib.error.URLError, OSError) as exc:
        print(f"NU  API-ul nu răspunde la {api} ({exc}). Pornește-l cu scripts\\windows\\porneste.cmd.")
        return 1
    print(f"OK  API-ul răspunde la {api}")
    print(f"{'OK ' if h.get('redis') else 'NU '} Redis")
    print(f"{'OK ' if h.get('claude') else 'NU '} Claude (cheia din .env){'' if h.get('claude') else ': hook-urile vin din textele de rezervă'}")
    print(f"{'OK ' if h.get('semnaturi_ml_dsa') else '-- '} Semnături ML-DSA{'' if h.get('semnaturi_ml_dsa') else ': așteaptă packages/pqcrypto'}")
    piese = cere(api, "GET", "/tracks")
    print(f"OK  Catalogul are {len(piese)} piese")

    try:
        job = cere(api, "POST", f"/tracks/{a.piesa}/radar/scan")
    except urllib.error.HTTPError as exc:
        print(f"NU  Nu pot porni scanarea radar: {exc.read().decode('utf-8', 'replace')}")
        return 1
    print(f"..  Scanare radar pornită ({job['id']}). Aștept un worker pe coada „radar”...")
    stare = job
    for _ in range(a.asteapta * 2):
        time.sleep(0.5)
        stare = cere(api, "GET", f"/jobs/{job['id']}")
        if stare["status"] in ("done", "failed"):
            break
    if stare["status"] == "done":
        print(f"OK  Worker-ul a terminat: {stare.get('step') or 'gata'}")
        print("\nTotul merge.")
        return 0
    if stare["status"] == "failed":
        print(f"NU  Job-ul a eșuat: {stare.get('error')}")
        return 1
    print(f"NU  Niciun worker n-a luat job-ul în {a.asteapta} s (stare: {stare['status']}, {stare.get('progress', 0)} %).")
    print("    Pornește worker-ul simulat (scripts\\windows\\worker-demo.cmd) sau worker-ul radar.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
