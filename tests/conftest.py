"""
Test isolation.

Runs before any application module is imported: every test uses a temporary
database, vector store and data folder, and the no-LLM fallback. The real
healthcare.db, vector_db/ and data/ are never touched.
"""
import atexit
import os
import shutil
import tempfile

_ROOT = tempfile.mkdtemp(prefix="healthcare_tests_")
atexit.register(shutil.rmtree, _ROOT, ignore_errors=True)

os.environ["HEALTHCARE_OFFLINE"] = "1"
os.environ["HEALTHCARE_DB_PATH"] = os.path.join(_ROOT, "healthcare.db")
os.environ["HEALTHCARE_VECTOR_PATH"] = os.path.join(_ROOT, "vector_db")
os.environ["HEALTHCARE_DATA_ROOT"] = os.path.join(_ROOT, "data")


import pytest  # noqa: E402  (environment must be set first)


def reset_database():
    """Replace the temporary test database with an empty one from schema.sql."""
    from database import engine, initialize_database
    from utils import config

    assert str(config.DATABASE_PATH).startswith(_ROOT), "refusing to reset"
    engine.dispose()
    config.DATABASE_PATH.unlink(missing_ok=True)
    initialize_database()


@pytest.fixture
def db():
    reset_database()


def make_patient(name="pat", number=1, password_hash="x"):
    from repository.auth_repository import AuthRepository
    return AuthRepository.register_patient(
        f"{name}_u", f"{name}@test.local", password_hash, None, name.title(),
        "Synthetic", f"900000000{number}", None, None, None, "Contact",
        "9000000000", "OTHER", "O+")


def make_doctor(name="doc", number=1, password_hash="x"):
    from repository.auth_repository import AuthRepository
    return AuthRepository.register_doctor(
        f"{name}_u", f"{name}@test.local", password_hash, name.title(),
        "Synthetic", 1, f"LIC-{name}-{number}", 1, f"910000000{number}", 5)
