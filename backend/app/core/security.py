"""Password hashing, tokens and small encrypted fields."""
import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from app.core import config
from services.auth_service import AuthService as LegacyAuth

N, R, P = 2 ** 14, 8, 5  # an OWASP-recommended setting


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _scrypt(password, salt, n, r, p):
    return Scrypt(salt, 32, n, r, p).derive(password.encode())


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, N, R, P)
    return f"scrypt${N}${R}${P}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    """(matches, needs_rehash). Also accepts the console app's PBKDF2 hashes."""
    if not stored.startswith("scrypt$"):
        return LegacyAuth.verify_password(password, stored), True
    try:
        _, n, r, p, salt, digest = stored.split("$")
        candidate = _scrypt(password, bytes.fromhex(salt), int(n), int(r), int(p))
        return (hmac.compare_digest(candidate, bytes.fromhex(digest)),
                (int(n), int(r), int(p)) != (N, R, P))
    except (ValueError, TypeError):
        return False, False


# Checked when an account does not exist, so both cases take the same time.
DUMMY_HASH = hash_password(secrets.token_hex(16))


def make_token(kind, user_id, minutes, **claims):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "kind": kind, "iat": now,
                       "exp": now + timedelta(minutes=minutes), **claims},
                      config.JWT_SECRET, algorithm="HS256")


def read_token(token, kind):
    """Claims, or None when the token is invalid, expired or of another kind."""
    try:
        claims = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"],
                            options={"require": ["exp", "sub", "kind"]})
    except jwt.PyJWTError:
        return None
    return claims if claims["kind"] == kind else None


def new_refresh_token():
    return secrets.token_urlsafe(48)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


_fernet = Fernet(base64.urlsafe_b64encode(base64.urlsafe_b64decode(config.FIELD_KEY)[:32]))


def encrypt_field(text):
    return _fernet.encrypt(text.encode()).decode()


def decrypt_field(text):
    return _fernet.decrypt(text.encode()).decode()
