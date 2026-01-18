"""SQLAlchemy database setup with SQLite/PostgreSQL support."""

from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from juniperware.core import get_settings


class Base(DeclarativeBase):
    """Base class for all database models.

    Includes common fields: id, created_at, updated_at.
    """

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


_engine = None
_session_factory = None


def get_engine(database_url: str | None = None) -> Any:
    """Get or create the database engine.

    Args:
        database_url: Database connection string. If None, uses settings.

    Returns:
        SQLAlchemy engine instance
    """
    global _engine

    if _engine is None:
        settings = get_settings()
        url = database_url or settings.database_url

        # SQLite-specific configuration
        if url.startswith("sqlite"):
            _engine = create_engine(
                url,
                connect_args={"check_same_thread": False},
                echo=settings.debug,
            )
            # Enable foreign keys for SQLite
            @event.listens_for(_engine, "connect")
            def set_sqlite_pragma(dbapi_connection: Any, connection_record: Any) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()
        else:
            # PostgreSQL configuration
            _engine = create_engine(
                url,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,
                echo=settings.debug,
            )

    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Get the session factory."""
    global _session_factory

    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    return _session_factory


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get a database session with automatic cleanup.

    Usage:
        with get_session() as session:
            session.add(model)
            session.commit()
    """
    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(database_url: str | None = None) -> None:
    """Initialize the database, creating all tables.

    Args:
        database_url: Database connection string. If None, uses settings.
    """
    engine = get_engine(database_url)
    Base.metadata.create_all(bind=engine)


def reset_engine() -> None:
    """Reset the engine and session factory (useful for testing)."""
    global _engine, _session_factory
    if _engine:
        _engine.dispose()
    _engine = None
    _session_factory = None
