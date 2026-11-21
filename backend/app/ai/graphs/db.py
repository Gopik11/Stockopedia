"""Database access for graph nodes.

The API passes the request's session in the graph config
(`config["configurable"]["db"]`), so nodes share it, tests can supply the
test database, and nothing opens a second connection per request. A graph
invoked without one (a script, a scheduled job) gets its own short-lived
session.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from langchain_core.runnables import RunnableConfig
from sqlalchemy.orm import Session

from app.db.session import SessionLocal


@contextmanager
def node_session(config: RunnableConfig | None) -> Iterator[Session]:
    provided = ((config or {}).get("configurable") or {}).get("db")
    if provided is not None:
        yield provided
        return
    with SessionLocal() as db:
        yield db
