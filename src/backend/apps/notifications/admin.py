from django.contrib import admin

from apps.common.admin import NoDeleteAdmin

from .models import EmailLog, Notification


@admin.register(Notification)
class NotificationAdmin(NoDeleteAdmin):
    list_display = ('id', 'recipient', 'type', 'title', 'read_at', 'created_at')
    list_filter = ('type',)

    def has_add_permission(self, request):
        return False  # written by the services only

    def has_change_permission(self, request, obj=None):
        return False

@admin.register(EmailLog)
class EmailLogAdmin(NoDeleteAdmin):
    list_display = ('id', 'recipient_email', 'subject', 'status', 'sent_at', 'created_at')
    list_filter = ('status',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False