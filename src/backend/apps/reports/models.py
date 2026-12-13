from django.conf import settings
from django.db import models

from apps.common.models import SoftDeleteModel


class ReportStatus(models.TextChoices):  # PA3 §5.2 / frontend domain.js
    PENDING = 'pending', 'Pending approval'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'
    ARCHIVED = 'archived', 'Archived'
    CLOSED = 'closed', 'Closed'


class Priority(models.TextChoices):
    LOW = 'Low', 'Low'
    MEDIUM = 'Medium', 'Medium'
    HIGH = 'High', 'High'


class Report(SoftDeleteModel):
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='reports')
    location = models.ForeignKey(
        'catalog.Location', on_delete=models.PROTECT, related_name='reports')
    title = models.CharField(max_length=255)
    description = models.TextField()  # 2,000 character limit is enforced by the serializer
    status = models.CharField(
        max_length=20, choices=ReportStatus.choices, default=ReportStatus.PENDING)
    priority = models.CharField(
        max_length=10, choices=Priority.choices, null=True, blank=True)
    is_updated = models.BooleanField(default=False)  # set on re-approval (Phase 6)
    tags = models.ManyToManyField(
        'catalog.Tag', through='ReportTag', related_name='reports', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at', '-id')
        # idx_reports_location from PA3 is the index Django already adds for the FK.
        indexes = [
            models.Index(fields=['status', '-created_at'], name='idx_reports_status_created'),
            models.Index(fields=['requester', '-created_at'],
                         name='idx_reports_requester_created'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=ReportStatus.values),
                name='report_status_valid'),
            models.CheckConstraint(
                condition=models.Q(priority__isnull=True)
                | models.Q(priority__in=Priority.values),
                name='report_priority_valid'),
        ]

    def __str__(self):
        return f'#{self.pk} {self.title}'


class ReportTag(models.Model):
    report = models.ForeignKey(
        Report, on_delete=models.PROTECT, related_name='report_tags')
    tag = models.ForeignKey(
        'catalog.Tag', on_delete=models.PROTECT, related_name='report_tags')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('report', 'tag'), name='uniq_report_tag'),
        ]

    def __str__(self):
        return f'{self.report_id} - {self.tag_id}'


class ReportRevision(models.Model):
    """An edit waiting for re-approval. Created by Phase 6; the table is added now."""
    report = models.ForeignKey(
        Report, on_delete=models.PROTECT, related_name='revisions')
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    title = models.CharField(max_length=255)
    description = models.TextField()
    location = models.ForeignKey(
        'catalog.Location', on_delete=models.PROTECT, related_name='+')
    revision_number = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('report_id', 'revision_number')
        constraints = [
            models.UniqueConstraint(
                fields=('report', 'revision_number'), name='uniq_revision_number'),
            models.CheckConstraint(
                condition=models.Q(revision_number__gt=0),
                name='revision_number_positive'),
        ]