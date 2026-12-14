from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import UserRole
from apps.common.pagination import PagePagination

from . import selectors, services
from .serializers import (
    MessageInputSerializer, StartConversationSerializer, conversation_payloads,
    message_payload)

MESSAGES_DEFAULT = 50
MESSAGES_MAX = 100


class IsRequesterOrTechnician(BasePermission):
    """The chat is between requesters and technicians; administrators stay out."""

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role in (
            UserRole.REQUESTER, UserRole.TECHNICIAN))


def _int_param(request, name, *, minimum=0, maximum=None):
    raw = request.query_params.get(name)
    if raw is None:
        return None
    try:
        value = int(raw)
    except ValueError:
        value = None
    if value is None or value < minimum or (maximum is not None and value > maximum):
        raise ValidationError({name: ['Must be a whole number.']})
    return value


def _state(conversation):
    reason = selectors.read_only_reasons([conversation])[conversation.pk]
    return {'readOnly': reason is not None, 'readOnlyReason': reason}


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated, IsRequesterOrTechnician])
def conversations_view(request):
    """GET: your chats, newest activity first (query: reportId, page, pageSize).
    POST: start the chat of a report, or get the one that already exists."""
    if request.method == 'POST':
        serializer = StartConversationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        conversation, created = services.start_conversation(
            actor=request.user, report_id=data['reportId'],
            technician_id=data.get('technicianId'))
        row = selectors.annotated_conversations(request.user).get(pk=conversation.pk)
        return Response(conversation_payloads(request.user, [row])[0],
                        status=201 if created else 200)

    rows = selectors.annotated_conversations(request.user)
    report_id = _int_param(request, 'reportId', minimum=1)
    if report_id is not None:
        rows = rows.filter(report_id=report_id)
    paginator = PagePagination()
    page = paginator.paginate_queryset(rows, request)
    return paginator.get_paginated_response(conversation_payloads(request.user, page))


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated, IsRequesterOrTechnician])
def messages_view(request, pk):
    """GET: oldest first. ``after`` = messages newer than that id (polling), ``before`` =
    older ones, neither = the latest ``limit``. Opening them marks the other person's
    messages as read. POST: send ``{content}``."""
    if request.method == 'POST':
        serializer = MessageInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = services.send_message(
            actor=request.user, conversation_id=pk,
            content=serializer.validated_data['content'])
        return Response(message_payload(message, request.user), status=201)

    conversation = selectors.get_participant_conversation(request.user, pk)
    after = _int_param(request, 'after')
    before = _int_param(request, 'before')
    if after is not None and before is not None:
        raise ValidationError({'before': ['Use either after or before, not both.']})
    limit = _int_param(request, 'limit', minimum=1, maximum=MESSAGES_MAX) or MESSAGES_DEFAULT
    messages, has_more = selectors.message_page(
        conversation, after=after, before=before, limit=limit)
    services.mark_read(actor=request.user, messages=messages)
    return Response({
        'items': [message_payload(m, request.user) for m in messages],
        'hasMore': has_more,
        **_state(conversation),
    })