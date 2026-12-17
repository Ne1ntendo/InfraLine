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
from concurrent.futures import ThreadPoolExecutor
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

def database_usage():
    """Total bytes of all saved attachments (registered as the quota provider)."""
    from django.db.models import Sum

    from .models import Attachment
    return Attachment.objects.aggregate(total=Sum('file_size'))['total'] or 0


def attach_files(stored, uploaded_by, **owner):
    """Save one Attachment per StoredFile. ``owner`` is exactly one of
    ``report=``, ``revision=`` or ``work_order=``."""
    from .models import Attachment
    return Attachment.objects.bulk_create([
        Attachment(
            uploaded_by=uploaded_by, file_name=item.file_name, file_url=item.key,
            file_size=item.file_size, attachment_type=item.attachment_type, **owner)
        for item in stored
    ])


def signed_download_urls(keys):
    """{key: signed url or None}. One bad file never breaks the whole page."""
    keys = list(keys)
    if not keys:
        return {}

    def sign(key):
        try:
            return signed_download_url(key)
        except Exception:
            logger.exception('Could not sign %s', key)
            return None

    with ThreadPoolExecutor(max_workers=min(5, len(keys))) as pool:
        return dict(zip(keys, pool.map(sign, keys)))


def signed_list_urls(keys):
    """{key: signed url} for the photos of a whole list, in one request. Photos are
    extra there, so if Storage fails the list is simply sent without them."""
    keys = list(keys)
    if not keys:
        return {}
    try:
        return get_storage().signed_urls(keys, settings.SIGNED_URL_TTL_SECONDS)
    except Exception:
        logger.exception('Could not sign the photos of a list')
        return {}
