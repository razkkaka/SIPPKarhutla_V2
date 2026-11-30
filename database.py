import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SQLITE_PATH = Path("/tmp/sipp_karhutla.db") if os.getenv("VERCEL") else (BASE_DIR / "sipp_karhutla.db")
DEFAULT_SQLITE_URL = f"sqlite:///{DEFAULT_SQLITE_PATH}"


def resolve_database_url() -> str:
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        return DEFAULT_SQLITE_URL
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql://", 1)
    return raw


DATABASE_URL = resolve_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine_kwargs = {"pool_pre_ping": True}
if IS_SQLITE:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_info() -> dict:
    dialect = "SQLite" if IS_SQLITE else "PostgreSQL"
    if IS_SQLITE:
        target = "sipp_karhutla.db (Lokal Relasional)"
    else:
        host_part = DATABASE_URL.split("@")[-1] if "@" in DATABASE_URL else "PostgreSQL Server"
        target = host_part
    return {
        "engine": dialect,
        "target": target,
        "status": "connected",
    }
