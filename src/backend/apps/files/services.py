"""File service used by the report, revision and work order flows.

Typical use inside a view::

    stored = store_files(request.FILES.getlist('files'), 'reports')
    try:
        with transaction.atomic():
            ...create the report and one Attachment per ``stored`` item...
    except Exception:
        discard_files(stored)   # the database rolled back, so remove the uploads
        raise

``StoredFile.key`` is what goes into ``attachments.file_url`` (PA3 §5.2).
"""
import logging
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.utils import timezone

from .exceptions import StorageFull
from .storage import get_storage
from .validators import validate_files

logger = logging.getLogger(__name__)

# Where in the bucket each kind of file goes.
FOLDERS = ('reports', 'revisions', 'evidence')


@dataclass(frozen=True)
class StoredFile:
    key: str          # storage path -> attachments.file_url
    file_name: str    # original name -> attachments.file_name
    file_size: int    # bytes -> attachments.file_size
    attachment_type: str  # 'image' | 'document' -> attachments.attachment_type
    content_type: str


_usage_provider = lambda: 0  # noqa: E731


def register_usage_provider(provider):
    """Phase 3 registers ``lambda: sum of Attachment.file_size`` here."""
    global _usage_provider
    _usage_provider = provider


def get_total_usage():
    return int(_usage_provider() or 0)


def _new_key(folder, extension):
    now = timezone.now()
    # Random name: the user's file name never becomes part of the storage path.
    return f'{folder}/{now:%Y/%m}/{uuid.uuid4().hex}{extension}'


def check_quota(incoming_bytes):
    if get_total_usage() + incoming_bytes > settings.TOTAL_STORAGE_QUOTA_BYTES:
        raise StorageFull()


def store_files(uploads, folder):
    """Validate all files, check the 800 MB quota, upload, return StoredFile list.

    Nothing is uploaded unless every file is valid. If one upload fails halfway,
    the ones already uploaded are removed again.
    """
    if folder not in FOLDERS:
        raise ValueError(f'Unknown folder {folder!r}.')
    uploads = list(uploads)
    if not uploads:
        return []
    validated = validate_files(uploads)
    check_quota(sum(v.size for v in validated))

    storage = get_storage()
    stored = []
    try:
        for item in validated:
            key = _new_key(folder, item.extension)
            storage.upload(key, item.upload.read(), item.content_type)
            stored.append(StoredFile(
                key, item.file_name, item.size, item.attachment_type, item.content_type))
    except Exception:
        discard_files(stored)
        raise
    return stored


def discard_files(stored):
    """Best-effort removal of uploads that were never saved to the database."""
    storage = get_storage()
    for item in stored:
        try:
            storage.delete(item.key)
        except Exception:
            logger.exception('Could not remove orphaned upload %s', item.key)


def signed_download_url(key):
    return get_storage().signed_url(key, settings.SIGNED_URL_TTL_SECONDS)
