"""
Backend settings. Import this before any shared module (database, rag, ...):
it puts the project root on the path and sets the storage locations they read.
"""
import base64
import os
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _load_env_file(path):
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            # A real environment variable wins over the file.
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


_load_env_file(Path(os.environ.get("BACKEND_ENV_FILE", BACKEND_ROOT / ".env")))

VAR = PROJECT_ROOT / "var"
os.environ.setdefault("HEALTHCARE_DATA_ROOT", str(VAR / "data"))
os.environ.setdefault("HEALTHCARE_VECTOR_PATH", str(VAR / "vector_db"))


def _flag(name, default="false"):
    return os.environ.get(name, default).lower() in ("1", "true", "yes")


def _secret(name):
    value = os.environ.get(name, "")
    try:
        long_enough = len(base64.urlsafe_b64decode(value)) >= 32
    except ValueError:
        long_enough = False
    if not long_enough:
        raise RuntimeError(f"{name} is missing or too short. Run scripts\\setup.ps1.")
    return value


DATABASE_URL = os.environ.get("HEALTHCARE_DATABASE_URL", "")
if not DATABASE_URL.startswith("postgresql"):
    raise RuntimeError("HEALTHCARE_DATABASE_URL must be a PostgreSQL URL. Run scripts\\setup.ps1.")
JWT_SECRET = _secret("JWT_SECRET")
FIELD_KEY = _secret("FIELD_KEY")
_secret("HEALTHCARE_FILE_KEY")

PRODUCTION = os.environ.get("APP_ENV", "development") == "production"
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000").rstrip("/")
ACCESS_MINUTES = int(os.environ.get("ACCESS_MINUTES", "15"))
SESSION_DAYS = int(os.environ.get("SESSION_DAYS", "7"))
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_MB", "25")) * 1024 * 1024
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "2555"))
RATE_LIMITS = _flag("RATE_LIMITS", "true")
RUN_WORKER = _flag("RUN_WORKER", "true")

STT_BASE_URL = os.environ.get("STT_BASE_URL", "").rstrip("/")
STT_API_KEY = os.environ.get("STT_API_KEY", "")
STT_MODEL = os.environ.get("STT_MODEL", "")

SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT") or 587)
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("SMTP_FROM", "")

# Traces can hold patient text, so LangSmith needs its own explicit switch.
if not _flag("ALLOW_LANGSMITH"):
    for _name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2"):
        os.environ[_name] = "false"

from utils import config as shared  # noqa: E402  (needs the path and variables above)

INSECURE_LLM_TLS = _flag("ALLOW_INSECURE_LLM_TLS")
if not INSECURE_LLM_TLS:
    # The root .env may switch certificate checks off; that alone is not enough here.
    shared.LLM_VERIFY_SSL = True
