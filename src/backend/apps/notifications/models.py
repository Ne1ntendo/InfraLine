from django.conf import settings
from django.db import models


class NotificationType(models.TextChoices):  # PA3 §5.2
    REPORT_APPROVED = 'report_approved', 'Report approved'
    REPORT_REJECTED = 'report_rejected', 'Report rejected'
    TECHNICIAN_ASSIGNED = 'technician_assigned', 'Technician assigned'
    TECHNICIAN_UNASSIGNED = 'technician_unassigned', 'Technician unassigned'
    PRIORITY_UPDATED = 'priority_updated', 'Priority updated'
    WORK_ORDER_HALTED = 'work_order_halted', 'Work order halted'
    WORK_ORDER_RESTORED = 'work_order_restored', 'Work order restored'


class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='notifications')
    report = models.ForeignKey(
        'reports.Report', null=True, blank=True, on_delete=models.PROTECT,
        related_name='notifications')
    work_order = models.ForeignKey(
        'workorders.WorkOrder', null=True, blank=True, on_delete=models.PROTECT,
        related_name='notifications')
    type = models.CharField(max_length=30, choices=NotificationType.choices)
    title = models.CharField(max_length=255)
    content = models.TextField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)  # NULL = unread
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-id')
        indexes = [
            models.Index(fields=['recipient', 'read_at', '-created_at'],
                         name='idx_notif_recip_read_created'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(type__in=NotificationType.values),
                name='notification_type_valid'),
        ]

    def __str__(self):
        return f'{self.type} -> {self.recipient_id}'

class EmailStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    SENT = 'sent', 'Sent'
    FAILED = 'failed', 'Failed'


class EmailLog(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    report = models.ForeignKey(
        'reports.Report', null=True, blank=True, on_delete=models.PROTECT,
        related_name='email_logs')
    work_order = models.ForeignKey(
        'workorders.WorkOrder', null=True, blank=True, on_delete=models.PROTECT,
        related_name='email_logs')
    recipient_email = models.EmailField(max_length=255)
    subject = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20, choices=EmailStatus.choices, default=EmailStatus.PENDING)
    sent_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-id')
        indexes = [
            models.Index(fields=['status', '-created_at'],
                         name='idx_email_logs_status_created'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=EmailStatus.values),
                name='email_log_status_valid'),
        ]

    def __str__(self):
        return f'{self.status} -> {self.recipient_email}'