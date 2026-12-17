"""The first photo of each report in a list (S01, S06, S08)."""
from .models import Attachment, AttachmentType
from .services import signed_list_urls


class ThumbnailMixin:
    """For paginated list views: gives every row on the page a ``thumbnail_url``, the
    signed link to the first photo of its report, or None. One query and one Storage
    request per page. ``report_id_field`` names the report id on a row."""
    report_id_field = 'pk'

    def paginate_queryset(self, queryset):
        rows = super().paginate_queryset(queryset)
        report_ids = [getattr(row, self.report_id_field) for row in rows]
        photos = Attachment.objects.alive().filter(
            report_id__in=report_ids, attachment_type=AttachmentType.IMAGE)
        first = {}  # report id -> storage key
        for report_id, key in photos.order_by('id').values_list('report_id', 'file_url'):
            first.setdefault(report_id, key)
        urls = signed_list_urls(first.values())
        for row, report_id in zip(rows, report_ids):
            row.thumbnail_url = urls.get(first.get(report_id))
        return rows


def with_thumbnail(payload, row):
    """Adds ``thumbnailUrl`` when the view uses ThumbnailMixin."""
    if hasattr(row, 'thumbnail_url'):
        payload['thumbnailUrl'] = row.thumbnail_url
    return payload
