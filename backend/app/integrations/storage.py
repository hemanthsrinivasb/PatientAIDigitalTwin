"""Private, encrypted storage for uploads. Nothing here is served directly."""
import hashlib
import io
import uuid
import zipfile
from pathlib import Path

import app.core.config as settings
from utils import config, file_crypto

ROOT = (config.DATA_ROOT / "input").resolve()

DOCUMENT_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg",
                  ".jpeg": "image/jpeg", ".tif": "image/tiff", ".tiff": "image/tiff",
                  ".bmp": "image/bmp",
                  ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
AUDIO_TYPES = {".webm": "audio/webm", ".wav": "audio/wav", ".mp3": "audio/mpeg",
               ".m4a": "audio/mp4", ".ogg": "audio/ogg"}


def _content_matches(suffix, data):
    """The bytes are what the file name says, whatever type the browser sent."""
    head = data[:16]
    if suffix == ".pdf":
        return b"%PDF-" in data[:1024]
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                # A small file must not unpack into something enormous.
                return ("word/document.xml" in archive.namelist()
                        and sum(i.file_size for i in archive.infolist()) < 200 * 1024 * 1024)
        except zipfile.BadZipFile:
            return False
    if suffix in DOCUMENT_TYPES:
        from PIL import Image
        expected = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".tif": "TIFF",
                    ".tiff": "TIFF", ".bmp": "BMP"}[suffix]
        try:
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
                return image.format == expected
        except Exception:
            return False
    return {".webm": head.startswith(b"\x1a\x45\xdf\xa3"),
            ".wav": head.startswith(b"RIFF") and head[8:12] == b"WAVE",
            ".mp3": head.startswith(b"ID3") or (head[:1] == b"\xff" and head[1:2] >= b"\xe0"),
            ".m4a": head[4:8] == b"ftyp",
            ".ogg": head.startswith(b"OggS")}.get(suffix, False)


def read_upload(upload, types):
    """(clean name, suffix, bytes). ValueError with a message that is safe to show."""
    name = "".join(c for c in Path((upload.filename or "").replace("\\", "/")).name
                   if c.isprintable() and c not in '<>:"|?*')[-150:].strip()
    suffix = Path(name).suffix.lower()
    if suffix not in types:
        raise ValueError(f"Unsupported file type. Allowed: {', '.join(sorted(types))}.")
    data = upload.file.read(settings.MAX_UPLOAD_BYTES + 1)
    if not data:
        raise ValueError("The file is empty.")
    if len(data) > settings.MAX_UPLOAD_BYTES:
        raise ValueError(f"The file is larger than {settings.MAX_UPLOAD_BYTES // 1048576} MB.")
    if not _content_matches(suffix, data):
        raise ValueError("The file's content does not match its type.")
    return name, suffix, data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(patient_id, suffix, data, folder=""):
    directory = ROOT / f"patient_{patient_id}" / folder
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid.uuid4().hex}{suffix}"
    path.write_bytes(file_crypto.seal(data))
    return path


def load(stored_path):
    path = Path(stored_path)
    if not path.is_absolute():
        path = settings.PROJECT_ROOT / path
    path = path.resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise FileNotFoundError("The stored file is missing.")
    return file_crypto.unseal(path.read_bytes())


def delete(path):
    Path(path).unlink(missing_ok=True)
