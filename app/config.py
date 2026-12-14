import os

DEFAULT_DB_URL = "postgresql://restaurants:restaurants@localhost:5432/restaurants"


def database_url() -> str:
    url = os.environ.get("DATABASE_URL", DEFAULT_DB_URL)
    # Hosting sites often hand out "postgres://..." URLs. SQLAlchemy needs the
    # dialect and driver spelled out: "postgresql+psycopg://...".
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url
