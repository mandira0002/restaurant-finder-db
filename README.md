# Restaurant Finder DB

A restaurant recommender for Lucknow, re-built on a normalized **PostgreSQL** database.
Work in progress: step 1 of 3 (schema and data load) is done.

Based on [shsarv/Restaurant-Recommendation-System](https://github.com/shsarv/Restaurant-Recommendation-System)
(MIT), which loaded CSV files into pandas. The original app, with my UI changes, is kept in `legacy/` for reference
and for benchmarking.

## Project layout

```
db/schema.sql              tables, constraints and indexes
etl/load_restaurants.py    loads the raw CSV into Postgres (extract, transform, load)
data/raw/main_rest.csv     raw Zomato export (493 rows, 28 duplicates)
docker-compose.yml         local Postgres 16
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
docker compose exec db psql -U restaurants -c "SELECT COUNT(*) FROM restaurants;"
```

## License

MIT. See [LICENSE](LICENSE). Original work © 2020 Sarvesh Kumar Sharma.
