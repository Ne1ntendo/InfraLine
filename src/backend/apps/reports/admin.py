from django.contrib import admin

from apps.common.admin import NoDeleteAdmin

from .models import ModerationRecord, Report, ReportRevision, ReportTag


class ReportTagInline(admin.TabularInline):
    model = ReportTag
    extra = 0
    autocomplete_fields = ('tag',)


@admin.register(Report)
class ReportAdmin(NoDeleteAdmin):
    list_display = ('id', 'title', 'requester', 'status', 'priority', 'is_updated',
                    'created_at', 'deleted_at')
    list_filter = ('status', 'priority', 'is_updated')
    search_fields = ('title', 'description')
    autocomplete_fields = ('requester', 'location')
    readonly_fields = ('created_at', 'updated_at', 'deleted_at')
    inlines = [ReportTagInline]


@admin.register(ReportRevision)
class ReportRevisionAdmin(NoDeleteAdmin):
    list_display = ('report', 'revision_number', 'status', 'edited_by', 'created_at')
    list_filter = ('status',)
    readonly_fields = ('created_at',)

    def has_add_permission(self, request):
        return False  # revisions are created by the edit flow (Phase 6)

@admin.register(ModerationRecord)
class ModerationRecordAdmin(NoDeleteAdmin):
    list_display = ('id', 'report', 'action', 'administrator', 'created_at')
    list_filter = ('action',)

    def has_add_permission(self, request):
        return False  # written by the moderation service only

    def has_change_permission(self, request, obj=None):
        return False