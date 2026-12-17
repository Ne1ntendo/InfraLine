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

class WorkOrderAssignment(models.Model):
    """One technician on one work order. Unassigning keeps the row (history)."""
    work_order = models.ForeignKey(
        WorkOrder, on_delete=models.PROTECT, related_name='assignments')
    technician = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='work_order_assignments')
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    assigned_at = models.DateTimeField(auto_now_add=True)
    unassigned_at = models.DateTimeField(null=True, blank=True)  # NULL = still assigned

    class Meta:
        ordering = ('id',)
        indexes = [
            models.Index(fields=['technician', 'work_order'],
                         condition=models.Q(unassigned_at__isnull=True),
                         name='idx_assign_tech_active'),
            models.Index(fields=['work_order'],
                         condition=models.Q(unassigned_at__isnull=True),
                         name='idx_assign_wo_active'),
        ]
        constraints = [
            # A technician can be on a work order only once at a time, but can be
            # unassigned and assigned again later.
            models.UniqueConstraint(
                fields=('work_order', 'technician'),
                condition=models.Q(unassigned_at__isnull=True),
                name='uniq_active_assignment'),
        ]

    @property
    def is_active(self):
        return self.unassigned_at is None

    def __str__(self):
        return f'WO#{self.work_order_id} - {self.technician_id}'


class WorkOrderHistory(models.Model):
    """Every status change of a work order, oldest entry has previous_status NULL.

    A priority change is kept here too, with the same status on both sides and the
    priorities in ``notes`` (see ``services.record_priority_change``)."""
    work_order = models.ForeignKey(
        WorkOrder, on_delete=models.PROTECT, related_name='history')
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    previous_status = models.CharField(
        max_length=20, choices=WorkOrderStatus.choices, null=True, blank=True)
    new_status = models.CharField(max_length=20, choices=WorkOrderStatus.choices)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-id')
        verbose_name_plural = 'work order history'
        indexes = [
            models.Index(fields=['work_order', '-created_at'],
                         name='idx_history_work_order_created'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(previous_status__isnull=True)
                | models.Q(previous_status__in=WorkOrderStatus.values),
                name='history_previous_status_valid'),
            models.CheckConstraint(
                condition=models.Q(new_status__in=WorkOrderStatus.values),
                name='history_new_status_valid'),
        ]

    def __str__(self):
        return f'WO#{self.work_order_id}: {self.previous_status} -> {self.new_status}'

class CompletionRecord(models.Model):
    """How and why a work order was closed (PA3 completion_records). Never changed."""
    work_order = models.OneToOneField(
        WorkOrder, on_delete=models.PROTECT, related_name='completion')
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    reason = models.TextField()  # 500 character limit is enforced by the service
    is_resolved = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(reason=''), name='completion_reason_not_empty'),
        ]

    def __str__(self):
        return f'WO#{self.work_order_id} closed'