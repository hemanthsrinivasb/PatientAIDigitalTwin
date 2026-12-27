"""
Application configuration.

AI settings are read ONLY from the project `.env` file, so that a key that
happens to exist in the operating system environment never causes patient
text to leave the machine.

Storage locations can be overridden with environment variables so that tests
run against temporary data instead of the real database and vector store.
"""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _read_env_file(path):
    values = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        values[name.strip()] = value.strip().strip('"').strip("'")
    return values


ENV = _read_env_file(PROJECT_ROOT / ".env")

# HEALTHCARE_OFFLINE=1 forces the no-LLM fallback even if .env holds a key.
OFFLINE = os.environ.get("HEALTHCARE_OFFLINE") == "1"

# The language model: any server with an OpenAI-compatible chat API.
# LLM_DISABLED=1 keeps every record on this machine while search stays at full
# strength. It can only switch the outside service off, never on.
LLM_API_KEY = ("" if OFFLINE or os.environ.get("LLM_DISABLED") == "1"
               else ENV.get("LLM_API_KEY", ""))
LLM_MODEL = ENV.get("LLM_MODEL", "")
LLM_BASE_URL = ENV.get("LLM_BASE_URL", "").rstrip("/")
# Set to false only for a trusted server with a broken certificate: the key and
# record text are then sent without checking who receives them.
LLM_VERIFY_SSL = ENV.get("LLM_VERIFY_SSL", "true").lower() not in ("0", "false", "no")
LLM_TIMEOUT_SECONDS = float(ENV.get("LLM_TIMEOUT_SECONDS", "90"))
LLM_MAX_RETRIES = int(ENV.get("LLM_MAX_RETRIES", "2"))
LLM_MAX_OUTPUT_TOKENS = int(ENV.get("LLM_MAX_OUTPUT_TOKENS", "4000"))

# Embeddings for vector search: "local" (runs on this machine) or "hashing"
# (word matching only).
EMBEDDING_BACKEND = (
    "hashing" if OFFLINE else ENV.get("EMBEDDING_BACKEND", "local").lower())
EMBEDDING_MODEL = ENV.get(
    "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

# Cross-encoder re-ranking of the hybrid search candidates.
RERANK_ENABLED = not OFFLINE and ENV.get("RERANK_ENABLED", "1") != "0"
RERANK_MODEL = ENV.get("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L6-v2")
RERANK_CANDIDATES = int(ENV.get("RERANK_CANDIDATES", "20"))
RERANK_TOP_K = int(ENV.get("RERANK_TOP_K", "5"))
RERANK_BATCH_SIZE = int(ENV.get("RERANK_BATCH_SIZE", "16"))
# Optional: drop candidates scoring below this. Off by default: on the
# evaluation set some correct passages score as low as unrelated ones
# (see the retrieval evaluation in README.md), so any cut-off would hide real answers.
# Score scales differ between models.
RERANK_MIN_SCORE = float(ENV.get("RERANK_MIN_SCORE", "-inf"))

# Without a language model the copilot lists records. A record found only by
# meaning is listed when it is this close (cosine distance, all-MiniLM-L6-v2),
# or when the re-ranker scores it at least this high. Keyword matches always are.
LISTING_MAX_DISTANCE = float(ENV.get("LISTING_MAX_DISTANCE", "0.72"))
LISTING_MIN_RERANK = float(ENV.get("LISTING_MIN_RERANK", "-9.0"))
LISTING_LIMIT = int(ENV.get("LISTING_LIMIT", "8"))


def _path(name, default):
    return Path(os.environ.get(name) or default).resolve()


# A full SQLAlchemy URL (the web backend sets it to PostgreSQL). Empty means the
# SQLite file below.
DATABASE_URL = os.environ.get("HEALTHCARE_DATABASE_URL", "")
# Base64 key that encrypts stored uploads; empty leaves them as plain files.
FILE_KEY = os.environ.get("HEALTHCARE_FILE_KEY", "")
DATABASE_PATH = _path("HEALTHCARE_DB_PATH", PROJECT_ROOT / "healthcare.db")
VECTOR_DB_PATH = _path("HEALTHCARE_VECTOR_PATH", PROJECT_ROOT / "vector_db")
DATA_ROOT = _path("HEALTHCARE_DATA_ROOT", PROJECT_ROOT / "data")
