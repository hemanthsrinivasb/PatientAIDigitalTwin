"""Alembic settings. The database address comes from backend/.env, never from alembic.ini."""
from alembic import context

from app.models import web  # noqa: F401  (registers every table)
from database import Base, engine


def include(obj, name, type_, reflected, compare_to):
    # Created and versioned by LangGraph itself.
    if type_ == "table":
        return not name.startswith("checkpoint")
    # Written by hand in migration 0002.
    return not (type_ == "index" and reflected and name.startswith(("idx_", "uq_appointment")))


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, include_object=include)
    with context.begin_transaction():
        context.run_migrations()
