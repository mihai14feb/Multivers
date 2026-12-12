"""Încarcă din nou datele demo („Noapte pe A2” și restul catalogului) în baza API-ului.

API-ul le încarcă singur la prima pornire, cu baza goală. Scriptul e pentru când vrei
să le pui la loc după teste. Rulare, din rădăcina repo-ului, cu mediul activat:
    python scripts/seed_demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from app.context import build_ctx  # noqa: E402
from app.seed import seed  # noqa: E402
from app.settings import get_settings  # noqa: E402

if __name__ == "__main__":
    ctx = build_ctx(get_settings())
    print(f"Am scris {seed(ctx)} înregistrări demo.")
