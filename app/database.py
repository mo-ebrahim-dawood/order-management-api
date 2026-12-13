import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, DeclarativeBase

load_dotenv()


def get_v3_url():
    url = os.getenv("V3_DATABASE_URL")
    if not url:
        raise RuntimeError("Set V3_DATABASE_URL in .env before running V3.")
    target = make_url(url)
    if target.get_backend_name() != "postgresql" or not target.database:
        raise RuntimeError("V3 requires a named PostgreSQL database.")
    legacy = os.getenv("DATABASE_URL")
    if legacy and make_url(legacy).database == target.database:
        raise RuntimeError("Use different database names for V2 and V3.")
    return target.set(drivername="postgresql+psycopg2")


engine = create_engine(get_v3_url())

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
