from django.contrib import admin

from apps.common.admin import NoDeleteAdmin

from .models import Conversation


# Message is deliberately not registered: the chat is private between its two
# participants, so message text is not shown in Django admin.
@admin.register(Conversation)
class ConversationAdmin(NoDeleteAdmin):
    list_display = ('id', 'report', 'requester', 'technician', 'is_closed',
                    'created_at', 'deleted_at')
    list_filter = ('is_closed',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False