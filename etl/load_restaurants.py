"""Load the raw Zomato CSV into the normalized PostgreSQL schema.

Extract   -> read data/raw/main_rest.csv (no header row)
Transform -> drop duplicate rows, clean text, split cuisines, parse highlights
Load      -> insert everything in ONE transaction, so a failure leaves the
             database unchanged instead of half-loaded

The script is safe to re-run: it empties the tables first, then reloads.

Usage:
    python etl/load_restaurants.py
    python etl/load_restaurants.py --csv path/to/file.csv
DATABASE_URL is read from the environment (see .env.example).
"""

import argparse
import ast
import csv
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import psycopg

DEFAULT_CSV = Path(__file__).resolve().parent.parent / "data" / "raw" / "main_rest.csv"
DEFAULT_DB_URL = "postgresql://restaurants:restaurants@localhost:5432/restaurants"

# The raw file has no header, so we name the columns ourselves (same order as food1.csv).
COLUMNS = [
    "res_id", "name", "url", "address", "city", "locality", "cuisines", "timings",
    "average_cost_for_one", "highlights", "aggregate_rating", "votes", "scope",
]


@dataclass
class Restaurant:
    id: int
    name: str
    url: str
    address: str
    city: str
    locality: str
    cuisines: list[str]
    timings: str | None
    average_cost_for_one: int
    highlights: list[str]
    aggregate_rating: float
    votes: int
    popularity_score: float


# ---------- Extract ----------

def extract(csv_path: Path) -> list[dict]:
    with open(csv_path, newline="", encoding="utf-8") as f:
        return [dict(zip(COLUMNS, row)) for row in csv.reader(f)]


# ---------- Transform ----------

def clean(text: str) -> str:
    """Trim and collapse repeated spaces."""
    return " ".join(text.split())


def split_cuisines(raw: str) -> list[str]:
    # "Cafe, North Indian, Chinese" -> ["Cafe", "North Indian", "Chinese"]
    return sorted({clean(c) for c in raw.split(",") if c.strip()})


def parse_highlights(raw: str) -> list[str]:
    # The column holds a Python list written as text: "['Delivery', 'Dinner']".
    # ast.literal_eval reads it safely (it only accepts literals, never runs code).
    value = ast.literal_eval(raw)
    if not isinstance(value, list):
        raise ValueError(f"highlights is not a list: {raw[:60]}")
    return sorted({clean(str(h)) for h in value if str(h).strip()})


def transform(rows: list[dict]) -> tuple[list[Restaurant], int]:
    """Returns the cleaned restaurants and how many duplicate rows were dropped."""
    by_id: dict[int, Restaurant] = {}
    duplicates = 0
    for row in rows:
        r = Restaurant(
            id=int(row["res_id"]),
            name=clean(row["name"]),
            url=row["url"].strip(),
            address=clean(row["address"]),
            city=clean(row["city"]),
            locality=clean(row["locality"]),
            cuisines=split_cuisines(row["cuisines"]),
            timings=clean(row["timings"]) or None,  # 2 rows have no timings
            average_cost_for_one=int(float(row["average_cost_for_one"])),
            highlights=parse_highlights(row["highlights"]),
            aggregate_rating=float(row["aggregate_rating"]),
            votes=int(row["votes"]),
            popularity_score=round(float(row["scope"]), 4),
        )
        if r.id in by_id:
            duplicates += 1
            continue  # the raw export repeats some restaurants; keep the first copy
        by_id[r.id] = r
    return list(by_id.values()), duplicates


# ---------- Load ----------

def load(conn: psycopg.Connection, restaurants: list[Restaurant]) -> None:
    with conn.transaction(), conn.cursor() as cur:
        # Start from empty tables so re-running gives the same result.
        cur.execute(
            "TRUNCATE restaurant_highlights, restaurant_cuisines, restaurants, "
            "highlights, cuisines, localities RESTART IDENTITY CASCADE"
        )

        # 1. Lookup tables first, because restaurants reference them.
        locality_ids = insert_lookup(
            cur, "INSERT INTO localities (name, city) VALUES (%s, %s) RETURNING id",
            sorted({(r.locality, r.city) for r in restaurants}),
        )
        cuisine_ids = insert_lookup(
            cur, "INSERT INTO cuisines (name) VALUES (%s) RETURNING id",
            sorted({(c,) for r in restaurants for c in r.cuisines}),
        )
        highlight_ids = insert_lookup(
            cur, "INSERT INTO highlights (name) VALUES (%s) RETURNING id",
            sorted({(h,) for r in restaurants for h in r.highlights}),
        )

        # 2. Restaurants. executemany sends all rows in one round of work.
        cur.executemany(
            """INSERT INTO restaurants (id, name, url, address, locality_id, timings,
                   average_cost_for_one, aggregate_rating, votes, popularity_score)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [
                (r.id, r.name, r.url, r.address, locality_ids[(r.locality, r.city)],
                 r.timings, r.average_cost_for_one, r.aggregate_rating, r.votes,
                 r.popularity_score)
                for r in restaurants
            ],
        )

        # 3. Join tables, which link restaurants to cuisines and highlights.
        cur.executemany(
            "INSERT INTO restaurant_cuisines (restaurant_id, cuisine_id) VALUES (%s, %s)",
            [(r.id, cuisine_ids[(c,)]) for r in restaurants for c in r.cuisines],
        )
        cur.executemany(
            "INSERT INTO restaurant_highlights (restaurant_id, highlight_id) VALUES (%s, %s)",
            [(r.id, highlight_ids[(h,)]) for r in restaurants for h in r.highlights],
        )


def insert_lookup(cur: psycopg.Cursor, sql: str, keys: list[tuple]) -> dict[tuple, int]:
    """Insert each key and return a {key: new id} map."""
    ids = {}
    for key in keys:
        cur.execute(sql, key)
        ids[key] = cur.fetchone()[0]
    return ids


def print_counts(conn: psycopg.Connection) -> None:
    for table in ["localities", "cuisines", "highlights", "restaurants",
                  "restaurant_cuisines", "restaurant_highlights"]:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<22} {count:>5}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    args = parser.parse_args()
    db_url = os.environ.get("DATABASE_URL", DEFAULT_DB_URL)

    raw = extract(args.csv)
    restaurants, duplicates = transform(raw)
    print(f"Read {len(raw)} rows, dropped {duplicates} duplicates, "
          f"loading {len(restaurants)} restaurants...")

    with psycopg.connect(db_url) as conn:
        load(conn, restaurants)
        print("Done. Row counts:")
        print_counts(conn)
    return 0


if __name__ == "__main__":
    sys.exit(main())
