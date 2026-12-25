"""Encryption of stored uploads (AES-256-GCM). Files without the marker are plain."""
import base64
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from utils import config

MAGIC = b"HCENC1\n"


def _cipher():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return AESGCM(base64.urlsafe_b64decode(config.FILE_KEY))


def seal(data):
    if not config.FILE_KEY:
        return data
    nonce = os.urandom(12)
    return MAGIC + nonce + _cipher().encrypt(nonce, data, MAGIC)


def unseal(blob):
    if not blob.startswith(MAGIC):
        return blob
    if not config.FILE_KEY:
        raise RuntimeError("HEALTHCARE_FILE_KEY is needed to read this file.")
    start = len(MAGIC)
    return _cipher().decrypt(blob[start:start + 12], blob[start + 12:], MAGIC)


@contextmanager
def readable(path):
    """Yield a path with plain content; a decrypted copy is deleted afterwards."""
    path = Path(path)
    with path.open("rb") as handle:
        encrypted = handle.read(len(MAGIC)) == MAGIC
    if not encrypted:
        yield path
        return
    descriptor, name = tempfile.mkstemp(suffix=path.suffix, prefix="hc_")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(unseal(path.read_bytes()))
        yield Path(name)
    finally:
        Path(name).unlink(missing_ok=True)
