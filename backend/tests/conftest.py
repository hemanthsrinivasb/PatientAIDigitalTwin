"""
Tests run on real PostgreSQL, in a database of their own per worker, with
temporary storage and no language model. The development database is never used.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

import psycopg

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND.parent)]


def _file_settings():
    path = BACKEND / ".env"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


_url = (os.environ.get("TEST_DATABASE_URL")
        or _file_settings()["HEALTHCARE_DATABASE_URL"].rsplit("/", 1)[0] + "/healthcare_test")
_worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
_name = f"{_url.rsplit('/', 1)[1]}_{_worker}"
_admin = _url.replace("+psycopg", "").rsplit("/", 1)[0] + "/postgres"
with psycopg.connect(_admin, autocommit=True) as _connection:
    _connection.execute(f'DROP DATABASE IF EXISTS "{_name}" WITH (FORCE)')
    _connection.execute(f'CREATE DATABASE "{_name}"')

_root = tempfile.mkdtemp(prefix="meridian_tests_")
atexit.register(shutil.rmtree, _root, ignore_errors=True)
os.environ.update(
    HEALTHCARE_DATABASE_URL=f"{_url.rsplit('/', 1)[0]}/{_name}", HEALTHCARE_OFFLINE="1",
    HEALTHCARE_DATA_ROOT=str(Path(_root, "data")), HEALTHCARE_VECTOR_PATH=str(Path(_root, "vector")),
    RATE_LIMITS="false", RUN_WORKER="false", STT_BASE_URL="", SMTP_HOST="", APP_ENV="development",
    FRONTEND_ORIGIN="http://localhost:3000")

import app.core.config  # noqa: E402,F401
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")

from fastapi.testclient import TestClient  # noqa: E402
from helpers import World  # noqa: E402

from app.core import security  # noqa: E402
from app.main import app  # noqa: E402

security.N = 2 ** 10  # quick hashes, for tests only


@pytest.fixture(scope="session")
def client():
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def world(client):
    return World(client)
