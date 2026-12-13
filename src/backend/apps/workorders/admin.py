from django.contrib import admin

from apps.common.admin import NoDeleteAdmin

from .models import (
    CompletionRecord, WorkOrder, WorkOrderAssignment, WorkOrderHistory)


@admin.register(WorkOrder)
class WorkOrderAdmin(NoDeleteAdmin):
    list_display = ('id', 'report', 'assigned_by', 'status', 'created_at',
                    'closed_at', 'deleted_at')
    list_filter = ('status',)
    search_fields = ('report__title', 'notes')
    autocomplete_fields = ('report', 'assigned_by')
    # status and closed_at only change through the services, which write history
    readonly_fields = ('status', 'closed_at', 'created_at', 'updated_at', 'deleted_at')

    def has_add_permission(self, request):
        return False  # created by approving a report


class ReadOnlyAdmin(NoDeleteAdmin):
    """For records that only the services write."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(WorkOrderAssignment)
class WorkOrderAssignmentAdmin(ReadOnlyAdmin):
    list_display = ('id', 'work_order', 'technician', 'assigned_by', 'assigned_at',
                    'unassigned_at')


@admin.register(WorkOrderHistory)
class WorkOrderHistoryAdmin(ReadOnlyAdmin):
    list_display = ('id', 'work_order', 'previous_status', 'new_status', 'updated_by',
                    'created_at')
    list_filter = ('new_status',)


@admin.register(CompletionRecord)
class CompletionRecordAdmin(ReadOnlyAdmin):
    list_display = ('id', 'work_order', 'closed_by', 'is_resolved', 'created_at')
    list_filter = ('is_resolved',)