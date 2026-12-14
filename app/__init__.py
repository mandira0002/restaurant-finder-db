"""Application factory: builds and configures the Flask app.

A factory (instead of a global `app = Flask(...)`) lets tests create an app
pointed at a test database, and keeps setup in one place.
"""

from flask import Flask

from . import db
from .config import database_url


def create_app(db_url: str | None = None) -> Flask:
    app = Flask(__name__)
    db.init_db(db_url or database_url())
    app.teardown_appcontext(db.remove_session)

    from .routes.api import api
    from .routes.web import web

    app.register_blueprint(web)
    app.register_blueprint(api, url_prefix="/api")
    return app
