"""Starting chats and sending messages (UC-09, FR-10).

Only the report's author and a technician assigned to its work order can chat.
Administrators are not participants.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.models import AccountStatus, User, UserRole
from apps.reports.models import Report
from apps.workorders.models import (
    OPEN_STATUSES, WorkOrder, WorkOrderAssignment, WorkOrderStatus)

from .exceptions import ChatNotAvailable, ConversationReadOnly
from .models import Conversation, Message
from .selectors import get_participant_conversation, read_only_reasons

MESSAGE_MAX = 2000
CAN_START_STATUSES = (*OPEN_STATUSES, WorkOrderStatus.HALTED)


def _assigned(report_id, technician_id):
    return WorkOrderAssignment.objects.filter(
        work_order__report_id=report_id, technician_id=technician_id,
        unassigned_at__isnull=True).exists()


def start_conversation(*, actor, report_id, technician_id=None):
    """Return ``(conversation, created)``. Asking twice returns the same chat."""
    report = Report.objects.alive().filter(pk=report_id).first()
    if report is None:
        raise NotFound('Report not found.')

    if actor.role == UserRole.REQUESTER:
        if report.requester_id != actor.pk:
            raise NotFound('Report not found.')
        if technician_id is None:
            raise ValidationError({'technicianId': ['Please select a technician.']})
        technician = User.objects.filter(
            pk=technician_id, role=UserRole.TECHNICIAN,
            status=AccountStatus.ACTIVE).first()
        if technician is None:
            raise ValidationError({'technicianId': ['Please select a valid technician.']})
        requester = actor
    elif actor.role == UserRole.TECHNICIAN:
        if technician_id is not None and technician_id != actor.pk:
            raise ValidationError({'technicianId': ['You can only chat as yourself.']})
        technician, requester = actor, report.requester
    else:
        raise NotFound('Report not found.')  # administrators are not participants

    existing = Conversation.objects.alive().filter(
        report=report, technician=technician)
    conversation = existing.first()
    if conversation is not None:
        return conversation, False

    work_order = WorkOrder.objects.alive().filter(report=report).first()
    if work_order is None:
        raise ChatNotAvailable()
    if not _assigned(report.pk, technician.pk):
        if actor.role == UserRole.TECHNICIAN:
            raise NotFound('Report not found.')
        raise ValidationError(
            {'technicianId': ['This technician is not assigned to the report.']})
    if work_order.status not in CAN_START_STATUSES:
        raise ChatNotAvailable()

    try:
        with transaction.atomic():
            conversation = Conversation.objects.create(
                report=report, requester=requester, technician=technician)
    except IntegrityError:  # the other participant started it at the same moment
        return existing.get(), False
    return conversation, True


def clean_content(content):
    content = (content or '').strip()
    if not content:
        raise ValidationError({'content': ['Please enter a message.']})
    if len(content) > MESSAGE_MAX:
        raise ValidationError(
            {'content': [f'The message is too long (max {MESSAGE_MAX} characters).']})
    return content


def send_message(*, actor, conversation_id, content):
    conversation = get_participant_conversation(actor, conversation_id)
    content = clean_content(content)
    with transaction.atomic():
        # Same lock as close_work_order and set_assignments take, so a message cannot
        # slip in while the chat is being closed. The read-only check comes after it.
        WorkOrder.objects.select_for_update().filter(
            report_id=conversation.report_id).first()
        if read_only_reasons([conversation])[conversation.pk]:
            raise ConversationReadOnly()
        message = Message.objects.create(
            conversation=conversation, sender=actor, content=content)
    return message


def mark_read(*, actor, messages):
    """Mark the other person's messages in ``messages`` as read, keeping the first time."""
    now = timezone.now()
    unread = [m for m in messages if m.sender_id != actor.pk and m.read_at is None]
    if unread:
        Message.objects.filter(
            pk__in=[m.pk for m in unread], read_at__isnull=True).update(read_at=now)
        for message in unread:
            message.read_at = now


def close_conversations(report_id):
    """Called when the work order closes (inside its transaction)."""
    Conversation.objects.filter(report_id=report_id).update(is_closed=True)