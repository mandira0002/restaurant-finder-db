"""Database engine and session handling.

The engine keeps a pool of open connections so each request doesn't pay to
reconnect. A scoped_session gives every request its own session, and
remove_session() closes it when the request ends.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

engine = None
Session = scoped_session(sessionmaker())


def init_db(url: str) -> None:
    global engine
    engine = create_engine(url, pool_pre_ping=True)
    Session.configure(bind=engine)


def remove_session(exception=None) -> None:
    Session.remove()
