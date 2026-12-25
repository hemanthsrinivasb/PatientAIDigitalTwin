"""
Copy the console app's healthcare.db into PostgreSQL.

The SQLite file is opened read-only and never changed. Everything happens in
one transaction: any error, or a row count that differs, leaves PostgreSQL as
it was. Runs only while the target has no users.
"""
import argparse
import sqlite3
from datetime import date, datetime

import _bootstrap  # noqa: F401
from sqlalchemy import Date, DateTime, Integer, delete, func, insert, select, text

from app.core.config import PROJECT_ROOT
from app.models import web
from database import Base, engine

NEW = {name for name, table in Base.metadata.tables.items()
       if any(m.class_.__module__ == web.__name__ for m in Base.registry.mappers
              if m.local_table is table)}


def convert(column, value):
    if value is None or not isinstance(value, str):
        return value
    if isinstance(column.type, DateTime):
        return datetime.fromisoformat(value)
    if isinstance(column.type, Date):
        return date.fromisoformat(value[:10])
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", nargs="?", default=PROJECT_ROOT / "healthcare.db")
    source = sqlite3.connect(f"file:{parser.parse_args().source}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    present = {r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    tables = [t for t in Base.metadata.sorted_tables if t.name not in NEW and t.name in present]
    skipped = present - {t.name for t in tables} - {"sqlite_sequence"}
    if skipped:
        raise SystemExit(f"Unknown tables, nothing copied: {', '.join(sorted(skipped))}")

    with engine.begin() as target:
        if target.scalar(select(func.count()).select_from(Base.metadata.tables["users"])):
            print("The database already has users: nothing was copied.")
            return
        for name in ("specialties", "departments"):  # replaced to keep the original IDs
            target.execute(delete(Base.metadata.tables[name]))
        total = 0
        for table in tables:
            columns = {r["name"] for r in source.execute(f'PRAGMA table_info("{table.name}")')}
            shared = [c for c in table.columns if c.name in columns]
            rows = [{c.name: convert(c, row[c.name]) for c in shared}
                    for row in source.execute(f'SELECT * FROM "{table.name}"')]
            if rows:
                target.execute(insert(table), rows)
            copied = target.scalar(select(func.count()).select_from(table))
            if copied != len(rows):
                raise SystemExit(f"{table.name}: {len(rows)} rows read, {copied} stored.")
            total += copied
            key = list(table.primary_key.columns)[0]
            if isinstance(key.type, Integer) and rows:
                target.execute(text(
                    f"SELECT setval(pg_get_serial_sequence('{table.name}', '{key.name}'), "
                    f"(SELECT max({key.name}) FROM {table.name}))"))
        users = Base.metadata.tables["users"]
        retired = target.execute(users.update().where(users.c.role == "ORGANIZATION")
                                 .values(status="INACTIVE")).rowcount
        # Doctors who already treated patients in the console app keep working.
        providers = Base.metadata.tables["providers"]
        target.execute(insert(web.ProviderVerification.__table__).from_select(
            ["provider_id", "status", "note"],
            select(providers.c.provider_id, text("'VERIFIED'"), text("'Imported from console'"))))
    print(f"Copied {total} rows in {len(tables)} tables; counts match. "
          f"{retired} organization accounts are inactive.")


if __name__ == "__main__":
    main()
