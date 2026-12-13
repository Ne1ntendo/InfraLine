"""Upload validation (S02, S04, S10): JPG, PNG or PDF, at most 10 MB each.

The file type is decided from the first bytes of the file. The extension and the
Content-Type header come from the client, so they are never trusted.
"""
import os
from dataclasses import dataclass

from django.conf import settings

from .exceptions import FileRejected

# (signature at start of file, canonical extension, mime type, attachment_type)
_SIGNATURES = (
    (b'\xff\xd8\xff', '.jpg', 'image/jpeg', 'image'),
    (b'\x89PNG\r\n\x1a\n', '.png', 'image/png', 'image'),
    (b'%PDF-', '.pdf', 'application/pdf', 'document'),
)
HEAD_BYTES = 16
MAX_FILE_NAME_LENGTH = 255  # attachments.file_name


@dataclass(frozen=True)
class ValidatedFile:
    upload: object
    file_name: str
    size: int
    extension: str
    content_type: str
    attachment_type: str


def clean_file_name(name):
    """Keep only the base name (no folders) and fit the 255-character column."""
    base = os.path.basename((name or '').replace('\\', '/')).strip() or 'file'
    if len(base) <= MAX_FILE_NAME_LENGTH:
        return base
    stem, ext = os.path.splitext(base)
    return stem[:MAX_FILE_NAME_LENGTH - len(ext)] + ext


def _sniff(upload):
    upload.seek(0)
    head = upload.read(HEAD_BYTES)
    upload.seek(0)
    for signature, ext, mime, kind in _SIGNATURES:
        if head.startswith(signature):
            return ext, mime, kind
    return None


def _max_mb():
    return settings.MAX_UPLOAD_BYTES // (1024 * 1024)


def check_file(upload):
    """Return ``(ValidatedFile, None)`` or ``(None, error message)``."""
    name = clean_file_name(getattr(upload, 'name', ''))
    size = upload.size
    if size == 0:
        return None, f'{name} is empty.'
    if size > settings.MAX_UPLOAD_BYTES:
        return None, f'{name} is larger than {_max_mb()} MB. Please choose a smaller file.'
    kind = _sniff(upload)
    if kind is None:
        return None, f'{name} is not a JPG, PNG or PDF file.'
    ext, mime, attachment_type = kind
    return ValidatedFile(upload, name, size, ext, mime, attachment_type), None


def validate_files(uploads):
    """Validate every file and report all problems at once.

    Raises FileRejected listing each bad file, so the form can show every error
    in one round trip (S02 shows errors for all files on Submit).
    """
    valid, errors = [], []
    for upload in uploads:
        validated, error = check_file(upload)
        if error:
            errors.append(error)
        else:
            valid.append(validated)
    if errors:
        raise FileRejected(errors)
    return valid
