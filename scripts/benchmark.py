"""Time the original pandas app against the new SQL queries.

Runs the same searches through both and reports the median time per request.
Needs the dev requirements (pandas, scikit-learn) and a loaded database.

    python scripts/benchmark.py
"""

import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.db import Session  # noqa: E402
from app.queries import search_restaurants, similar_restaurants  # noqa: E402
from app.validation import SearchParams  # noqa: E402

ROUNDS = 20
SEARCHES = [  # (people, min_budget, max_budget, cuisine, locality)
    (2, 0, 1000, "North Indian", "Gomti Nagar"),
    (4, 400, 2400, "Chinese", "Hazratganj"),
    (1, 0, 300, "Fast Food", "Aliganj"),
    (2, 200, 1200, "Mughlai", "Chowk"),
    (3, 0, 1500, "Continental", "Gomti Nagar"),
    (2, 0, 800, "Desserts", "Aminabad"),
]
FAVOURITES = ["The Drowning Street", "Mubeen's", "Spice Caves"]


def load_legacy():
    """Import the original app.py. It reads food1.csv from the current folder at import time."""
    legacy_dir = ROOT / "legacy"
    cwd = os.getcwd()
    os.chdir(legacy_dir)
    sys.path.insert(0, str(legacy_dir))
    try:
        import app as legacy_app  # noqa: F401  (the legacy module, not our package)
    finally:
        os.chdir(cwd)
        sys.path.remove(str(legacy_dir))
    return legacy_app


def median_ms(fn, rounds=ROUNDS) -> float:
    fn()  # warm-up: first call pays one-off costs (imports, connection, caches)
    times = []
    for _ in range(rounds):
        start = time.perf_counter()
        fn()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def main() -> None:
    create_app()  # connects SQLAlchemy to DATABASE_URL

    # Our package is also called "app", so load it first, then swap in the legacy module.
    ours = sys.modules.pop("app")
    legacy = load_legacy()
    sys.modules["app"] = ours

    def old_search():
        for people, lo, hi, cuisine, locality in SEARCHES:
            legacy.calc(hi, people, lo, cuisine, locality)

    def new_search():
        for people, lo, hi, cuisine, locality in SEARCHES:
            params = SearchParams(people=people, min_budget=lo, max_budget=hi,
                                  cuisine=cuisine, locality=locality, limit=10)
            [r.to_dict() for r in search_restaurants(Session, params)]
            Session.remove()

    ids = {name: Session.execute(
        __import__("sqlalchemy").text("SELECT id FROM restaurants WHERE name = :n LIMIT 1"), {"n": name}
    ).scalar_one() for name in FAVOURITES}

    def old_similar():
        for name in FAVOURITES:
            legacy.rest_rec(100000, 1, 0, [""], list(legacy.lko_rest.locality.unique()), name)

    def new_similar():
        for name in FAVOURITES:
            [r.to_dict() for r, _ in similar_restaurants(Session, ids[name], limit=10)]
            Session.remove()

    rows = [
        ("Search", len(SEARCHES), median_ms(old_search), median_ms(new_search)),
        ("Similar restaurants", len(FAVOURITES), median_ms(old_similar), median_ms(new_similar)),
    ]
    print(f"Median over {ROUNDS} rounds, per request:\n")
    print(f"{'Operation':<22}{'pandas (ms)':>14}{'SQL (ms)':>12}{'faster':>10}")
    for name, n, old, new in rows:
        print(f"{name:<22}{old / n:>14.2f}{new / n:>12.2f}{old / new:>9.1f}x")


if __name__ == "__main__":
    main()
