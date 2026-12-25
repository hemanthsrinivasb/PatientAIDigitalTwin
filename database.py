from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from utils import config


BASE_DIR = Path(__file__).resolve().parent

DB_NAME = config.DATABASE_PATH
SCHEMA_FILE = BASE_DIR / "schema.sql"

DATABASE_URL = config.DATABASE_URL or f"sqlite:///{DB_NAME.as_posix()}"
IS_SQLITE = DATABASE_URL.startswith("sqlite")


engine = create_engine(DATABASE_URL, echo=False) if IS_SQLITE else create_engine(
    DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20,
    # CURRENT_TIMESTAMP defaults are UTC, as they are in SQLite.
    connect_args={"options": "-c timezone=UTC"})


@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    if not IS_SQLITE:
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


def get_session():
    return SessionLocal()


def initialize_database():
    """
    Initialize database using existing schema.sql.
    """

    if not SCHEMA_FILE.exists():
        print(f"Schema file not found: {SCHEMA_FILE}")
        return

    schema = SCHEMA_FILE.read_text(encoding="utf-8")

    raw_connection = engine.raw_connection()

    try:
        raw_connection.executescript(schema)
        raw_connection.commit()

        print("Database initialized successfully.")

    except Exception:
        raw_connection.rollback()
        raise

    finally:
        raw_connection.close()


def schema_is_current():
    """False for a database created before roles moved to users.role."""
    with engine.connect() as connection:
        columns = connection.execute(text("PRAGMA table_info(users)")).all()
    return any(column[1] == "role" for column in columns)


# Columns added after the 30-table schema; existing databases get them at startup.
ADDED_COLUMNS = (
    ("providers", "availability", "TEXT"),
    ("notifications", "provider_id", "INTEGER REFERENCES providers(provider_id)"),
    ("document_chunks", "page_start", "INTEGER"),
    ("document_chunks", "page_end", "INTEGER"),
    ("document_chunks", "section", "TEXT"),
)


# Added after the 30-table schema; created in existing databases at startup.
WAITLIST_TABLE = """CREATE TABLE IF NOT EXISTS waitlist (
    waitlist_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    provider_id INTEGER NOT NULL REFERENCES providers(provider_id),
    wanted_date DATE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('WAITING', 'BOOKED', 'CANCELLED')),
    created_at DATETIME
)"""


def add_missing_columns():
    """Additive only: existing rows are kept and the new values start empty."""
    with engine.begin() as connection:
        connection.execute(text(WAITLIST_TABLE))
        for table, column, definition in ADDED_COLUMNS:
            columns = connection.execute(text(f"PRAGMA table_info({table})")).all()
            if columns and column not in {row[1] for row in columns}:
                connection.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))


def initialize_system():
    """
    Initialize database if it does not exist.
    """

    if not IS_SQLITE:
        raise RuntimeError("Use Alembic to create or upgrade this database.")

    if DB_NAME.exists():
        if not schema_is_current():
            raise RuntimeError(
                "The database uses the old schema. Close the application, "
                "rename healthcare.db and run again to create a new one.")
        add_missing_columns()
        print("Existing database found.")
        return

    print("Creating new database...")

    initialize_database()