from django.conf import settings
from django.db import models
from django.db.models.functions import Length, Trim
from django.db.models.lookups import GreaterThan

from apps.common.models import SoftDeleteModel


class Conversation(SoftDeleteModel):
    """A private chat between the author of a report and one assigned technician."""
    report = models.ForeignKey(
        'reports.Report', on_delete=models.PROTECT, related_name='conversations')
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='conversations_as_requester')
    technician = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='conversations_as_technician')
    # Set when the work order closes (PA3). Whether the chat is read-only is always
    # computed from the live work order and assignment, see selectors.read_only_reasons.
    is_closed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-id')
        constraints = [
            models.UniqueConstraint(
                fields=('report', 'technician'), name='uniq_conversation_report_tech'),
            models.CheckConstraint(
                condition=~models.Q(requester=models.F('technician')),
                name='conversation_distinct_participants'),
        ]

    def __str__(self):
        return f'Chat#{self.pk} report {self.report_id}'


class Message(SoftDeleteModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.PROTECT, related_name='messages')
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    content = models.TextField()  # 2,000 character limit is enforced by the service
    sent_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)  # NULL = unread

    class Meta:
        ordering = ('id',)
        indexes = [
            models.Index(fields=['conversation', 'sent_at'],
                         name='idx_messages_conversation_sent'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=GreaterThan(Length(Trim('content')), 0),
                name='message_content_not_blank'),
        ]

    def __str__(self):
        return f'Message#{self.pk} in chat {self.conversation_id}'