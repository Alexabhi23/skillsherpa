"""Database engine, session factory, and table initialisation."""

from __future__ import annotations

from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

_settings = get_settings()


def _make_engine(url: str):
    connect_args: dict = {}
    engine_kwargs: dict = {"echo": False}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    else:
        engine_kwargs["pool_pre_ping"] = True
    return create_engine(url, connect_args=connect_args, **engine_kwargs)


# Pooled connection for application query traffic; direct connection for DDL/migrations.
engine = _make_engine(_settings.DATABASE_URL)
ddl_engine = (
    _make_engine(_settings.DATABASE_URL_UNPOOLED)
    if _settings.DATABASE_URL_UNPOOLED != _settings.DATABASE_URL
    else engine
)


def init_db() -> None:
    """Create all tables using the direct (unpooled) connection."""
    import app.models  # noqa: F401 – ensure models are registered

    SQLModel.metadata.create_all(ddl_engine)


def get_session():
    """Yield a database session for FastAPI Depends."""
    with Session(engine) as session:
        yield session
