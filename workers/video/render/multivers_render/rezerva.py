"""Descarcă dinainte filmările de rezervă (Pixabay), cât e net bun. La demo, clipurile le iau de pe disc.

    python -m multivers_render.rezerva            # câte 3 filmări pentru fiecare variantă, în data/stoc
    python -m multivers_render.rezerva --cate 5

Cere PIXABAY_API_KEY în mediu (workere-reale.ps1 o încarcă din .env). Se poate rula de mai multe ori:
ce e descărcat nu se mai descarcă.
"""

import argparse
import sys

from .worker import make_stock


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Descarcă dinainte filmările de rezervă de pe Pixabay.")
    parser.add_argument("--cate", type=int, default=3, help="Câte filmări pentru fiecare variantă (implicit 3).")
    args = parser.parse_args(argv)

    stock = make_stock()
    if not stock.key:
        print(f"Lipsește PIXABAY_API_KEY. Pune-o în .env. Acum sunt {len(stock.cached())} filmări descărcate în {stock.dir}.")
        return 1
    print(f"Descarc filmările de rezervă în {stock.dir}:")
    ready = stock.prefetch(per_variant=max(1, args.cate), on_step=lambda m: print("  " + m))
    missing = [v for v, n in ready.items() if n == 0]
    total = len(stock.cached())
    if missing:
        print(f"Fără filmări pentru: {', '.join(missing)}. În total sunt {total} pe disc.")
        return 1
    print(f"Gata: {total} filmări pe disc. La demo, clipurile fără filmarea artistului nu mai așteaptă după net.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
