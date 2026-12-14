# Restaurant Finder DB

A restaurant recommender for Lucknow, re-built on a normalized **PostgreSQL** database.
Work in progress: steps 1 and 2 of 3 are done (database, then the app and API on top of it).

Based on [shsarv/Restaurant-Recommendation-System](https://github.com/shsarv/Restaurant-Recommendation-System)
(MIT), which loaded CSV files into pandas. The original app, with my UI changes, is kept in `legacy/` for reference
and for benchmarking.

## Project layout

```
app/                       Flask app: models, queries, validation, web pages and JSON API
  queries.py               every database query (search, similar restaurants, lists)
  routes/api.py            JSON endpoints under /api
  routes/web.py            HTML pages
db/schema.sql              tables, constraints and indexes
etl/load_restaurants.py    loads the raw CSV into Postgres (extract, transform, load)
scripts/benchmark.py       times the old pandas code against the new SQL queries
data/raw/main_rest.csv     raw Zomato export (493 rows, 28 duplicates)
docker-compose.yml         local Postgres 16
wsgi.py                    entry point for flask run / gunicorn
legacy/                    the original pandas/Flask app
```

## Database schema

```
localities 1───* restaurants *───* cuisines      (through restaurant_cuisines)
                             *───* highlights    (through restaurant_highlights)
```

| Table | Rows |
|---|---|
| restaurants | 465 |
| localities | 46 |
| cuisines | 55 |
| highlights | 74 |
| restaurant_cuisines | 1,244 |
| restaurant_highlights | 5,391 |

## Run it locally

Needs Docker and Python 3.11+.

```bash
cp .env.example .env
docker compose up -d db                    # starts Postgres and creates the tables
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python etl/load_restaurants.py             # loads the CSV (safe to re-run)
flask --app wsgi run --debug              # http://127.0.0.1:5000
```

## API

| Method and path | What it returns |
|---|---|
| `GET /api/restaurants?people=2&max_budget=1000&cuisine=Chinese&locality=Hazratganj&limit=10` | Matching restaurants, most popular first. Budgets are for the whole group. All filters optional. |
| `GET /api/restaurants/<id>` | One restaurant with its highlights |
| `GET /api/restaurants/<id>/similar?limit=5` | Restaurants with the most similar highlights (cosine similarity, computed in SQL). Accepts the search filters too. |
| `GET /api/localities`, `GET /api/cuisines` | Names with restaurant counts |
| `GET /api/health` | `{"status": "ok"}` when the database is reachable |

Bad input returns `400` with a message per field, for example
`{"error": "invalid input", "details": {"people": "must be between 1 and 50"}}`.

## Performance

`python scripts/benchmark.py` (needs `pip install -r requirements-dev.txt`) runs the same requests
through the original pandas code and the new SQL queries:

| Operation | pandas | PostgreSQL | |
|---|---|---|---|
| Similar restaurants | ~69 ms | ~7 ms | about 9x faster |
| Filtered search | ~3 ms | ~4 ms | about the same |

Similar restaurants used to rebuild a scikit-learn matrix on every request; now Postgres computes
cosine similarity from the join table with `COUNT`s. Search is about the same at 465 rows because
pandas keeps the whole file in memory; the database version adds persistence, concurrent access
and indexes that matter as the data grows. Measured on a Linux test machine; numbers vary by machine.

## License

MIT. See [LICENSE](LICENSE). Original work © 2020 Sarvesh Kumar Sharma.
