from django.conf import settings
from django.db import models
from apps.common.models import SoftDeleteModel

MAX_FILE_BYTES = 10 * 1024 * 1024  # PA3: file_size <= 10485760


class AttachmentType(models.TextChoices):
    IMAGE = 'image', 'Image'
    DOCUMENT = 'document', 'Document'
    OTHER = 'other', 'Other'


class Attachment(SoftDeleteModel):
    """A file owned by exactly one of: a report, a revision or a work order."""
    report = models.ForeignKey(
        'reports.Report', null=True, blank=True, on_delete=models.PROTECT,
        related_name='attachments')
    revision = models.ForeignKey(
        'reports.ReportRevision', null=True, blank=True, on_delete=models.PROTECT,
        related_name='attachments')
    work_order = models.ForeignKey(
        'workorders.WorkOrder', null=True, blank=True, on_delete=models.PROTECT,
        related_name='attachments')
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    file_name = models.CharField(max_length=255)
    file_url = models.CharField(max_length=500)  # storage key, never a public URL
    file_size = models.BigIntegerField()
    attachment_type = models.CharField(max_length=20, choices=AttachmentType.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('id',)
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(report__isnull=False, revision__isnull=True,
                             work_order__isnull=True)
                    | models.Q(report__isnull=True, revision__isnull=False,
                               work_order__isnull=True)
                    | models.Q(report__isnull=True, revision__isnull=True,
                               work_order__isnull=False)),
                name='attachment_exactly_one_owner'),
            models.CheckConstraint(
                condition=models.Q(file_size__gt=0, file_size__lte=MAX_FILE_BYTES),
                name='attachment_size_valid'),
            models.CheckConstraint(
                condition=models.Q(attachment_type__in=AttachmentType.values),
                name='attachment_type_valid'),
        ]

    def __str__(self):
        return self.file_name