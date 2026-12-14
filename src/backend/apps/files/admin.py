from django.contrib import admin

from apps.common.admin import NoDeleteAdmin

from .models import Attachment


@admin.register(Attachment)
class AttachmentAdmin(NoDeleteAdmin):
    list_display = ('file_name', 'attachment_type', 'file_size', 'report', 'work_order',
                    'uploaded_by', 'created_at', 'deleted_at')
    list_filter = ('attachment_type',)

    def has_add_permission(self, request):
        return False  # files only enter through the upload service

    def has_change_permission(self, request, obj=None):
        return False