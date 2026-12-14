"""Read-side helpers for the private chat (UC-09)."""
from django.db.models import Count, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from rest_framework.exceptions import NotFound

from apps.workorders.models import (
    WorkOrder, WorkOrderAssignment, WorkOrderStatus)

from .models import Conversation, Message

CLOSED_STATUSES = (WorkOrderStatus.CLOSED, WorkOrderStatus.ARCHIVED)
WORK_ORDER_CLOSED = 'work_order_closed'
TECHNICIAN_UNASSIGNED = 'technician_unassigned'


def conversations_of(user):
    """Conversations the user takes part in. Administrators have none."""
    return Conversation.objects.alive().filter(
        Q(requester=user) | Q(technician=user))


def get_participant_conversation(user, pk):
    """404 for a missing chat and for someone else's chat alike."""
    conversation = (conversations_of(user).filter(pk=pk)
                    .select_related('report', 'requester', 'technician').first())
    if conversation is None:
        raise NotFound('Conversation not found.')
    return conversation


def read_only_reasons(conversations):
    """{conversation id: reason or None}, in two queries for any number of chats.

    A chat is read-only when its work order is closed (or gone), or when the
    technician is no longer assigned to it. A halted work order (pending edit)
    keeps the chat open.
    """
    conversations = list(conversations)
    if not conversations:
        return {}
    report_ids = {c.report_id for c in conversations}
    work_orders = {w.report_id: w for w in
                   WorkOrder.objects.filter(report_id__in=report_ids)}
    active = set(WorkOrderAssignment.objects.filter(
        work_order__report_id__in=report_ids, unassigned_at__isnull=True,
    ).values_list('work_order__report_id', 'technician_id'))

    reasons = {}
    for c in conversations:
        work_order = work_orders.get(c.report_id)
        if (c.is_closed or work_order is None or work_order.deleted_at is not None
                or work_order.status in CLOSED_STATUSES):
            reasons[c.pk] = WORK_ORDER_CLOSED
        elif (c.report_id, c.technician_id) not in active:
            reasons[c.pk] = TECHNICIAN_UNASSIGNED
        else:
            reasons[c.pk] = None
    return reasons


def annotated_conversations(user):
    """The user's chats with unread count and last activity, newest activity first."""
    last_message = Message.objects.alive().filter(
        conversation=OuterRef('pk')).order_by('-id')
    return (conversations_of(user)
            .select_related('report', 'requester', 'technician')
            .annotate(
                last_message_id=Subquery(last_message.values('id')[:1]),
                last_activity=Coalesce(
                    Subquery(last_message.values('sent_at')[:1]), 'created_at'),
                unread_count=Count(
                    'messages',
                    filter=Q(messages__read_at__isnull=True,
                             messages__deleted_at__isnull=True)
                    & ~Q(messages__sender=user)))
            .order_by('-last_activity', '-id'))


def unread_message_count(user):
    """Messages sent to the user that they have not opened yet (header badge)."""
    return (Message.objects.alive()
            .filter(conversation__deleted_at__isnull=True, read_at__isnull=True)
            .filter(Q(conversation__requester=user) | Q(conversation__technician=user))
            .exclude(sender=user).count())


def message_page(conversation, *, after=None, before=None, limit=50):
    """Messages oldest first, plus whether more exist in the direction asked for.

    ``after``: messages newer than that id (polling). ``before``: older ones.
    Neither: the latest ``limit``.
    """
    rows = Message.objects.alive().filter(conversation=conversation).select_related('sender')
    if after is not None:
        page = list(rows.filter(id__gt=after).order_by('id')[:limit + 1])
        return page[:limit], len(page) > limit
    if before is not None:
        rows = rows.filter(id__lt=before)
    page = list(rows.order_by('-id')[:limit + 1])
    return page[:limit][::-1], len(page) > limit