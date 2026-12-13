from django.conf import settings
from django.db import models

from apps.common.models import SoftDeleteModel


class WorkOrderStatus(models.TextChoices):
    ASSIGNED = 'assigned', 'Assigned'
    IN_PROGRESS = 'in_progress', 'In progress'
    CLOSED = 'closed', 'Closed'
    HALTED = 'halted', 'Halted'
    ARCHIVED = 'archived', 'Archived'


# Only these show on the forum.
OPEN_STATUSES = (WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS)


class WorkOrder(SoftDeleteModel):
    report = models.OneToOneField(
        'reports.Report', on_delete=models.PROTECT, related_name='work_order')
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='assigned_work_orders')
    status = models.CharField(
        max_length=20, choices=WorkOrderStatus.choices, default=WorkOrderStatus.ASSIGNED)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-created_at', '-id')
        indexes = [
            models.Index(fields=['status', '-created_at'],
                         name='idx_work_orders_status_created'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=WorkOrderStatus.values),
                name='work_order_status_valid'),
        ]

    def __str__(self):
        return f'WO#{self.pk} ({self.status})'