from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from .config import settings
from .models import Base


def resolve_database_url(raw_url: str) -> str:
    if raw_url.startswith("sqlite:///") and ":memory:" not in raw_url:
        database_path = raw_url.removeprefix("sqlite:///")
        if not Path(database_path).is_absolute():
            resolved = settings.base_dir / database_path
            return f"sqlite:///{resolved.as_posix()}"
    return raw_url


database_url = resolve_database_url(settings.database_url)
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=connect_args)

if database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db(target_engine=None) -> None:
    Base.metadata.create_all(bind=target_engine or engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
