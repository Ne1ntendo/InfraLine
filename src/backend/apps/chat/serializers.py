from rest_framework import serializers


class StartConversationSerializer(serializers.Serializer):
    reportId = serializers.IntegerField(min_value=1)
    technicianId = serializers.IntegerField(min_value=1, required=False)


class MessageInputSerializer(serializers.Serializer):
    # Emptiness and length are checked by services.clean_content.
    content = serializers.CharField(
        allow_blank=True, trim_whitespace=False,
        error_messages={'required': 'Please enter a message.',
                        'null': 'Please enter a message.'})


def message_payload(message, user):
    return {
        'id': message.pk,
        'conversationId': message.conversation_id,
        'senderId': message.sender_id,
        'senderName': message.sender.full_name,
        'isMine': message.sender_id == user.pk,
        'content': message.content,
        'sentAt': serializers.DateTimeField().to_representation(message.sent_at),
        'readAt': (serializers.DateTimeField().to_representation(message.read_at)
                   if message.read_at else None),
    }


def conversation_payloads(user, conversations, last_messages=None):
    """Chat list items. ``conversations`` come from selectors.annotated_conversations."""
    from .models import Message
    from .selectors import read_only_reasons

    conversations = list(conversations)
    reasons = read_only_reasons(conversations)
    if last_messages is None:
        ids = [c.last_message_id for c in conversations if c.last_message_id]
        last_messages = {m.pk: m for m in Message.objects.filter(
            pk__in=ids).select_related('sender')}
    items = []
    for c in conversations:
        other = c.technician if c.requester_id == user.pk else c.requester
        last = last_messages.get(c.last_message_id)
        items.append({
            'id': c.pk,
            'report': {'id': c.report_id, 'title': c.report.title},
            'counterpart': {'id': other.pk, 'fullName': other.full_name,
                            'role': other.role},
            'lastMessage': message_payload(last, user) if last else None,
            'unreadCount': c.unread_count,
            'readOnly': reasons[c.pk] is not None,
            'readOnlyReason': reasons[c.pk],
            'createdAt': serializers.DateTimeField().to_representation(c.created_at),
        })
    return items