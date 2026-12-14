from rest_framework import status
from rest_framework.exceptions import APIException


class ChatNotAvailable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'A chat can only be started for a report with an active work order.'
    default_code = 'chat_not_available'


class ConversationReadOnly(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This chat is read-only.'
    default_code = 'conversation_read_only'