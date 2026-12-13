from django.contrib import admin

from apps.common.admin import NoDeleteAdmin

from .models import WorkOrder, WorkOrderAssignment, WorkOrderHistory


@admin.register(WorkOrder)
class WorkOrderAdmin(NoDeleteAdmin):
    list_display = ('id', 'report', 'assigned_by', 'status', 'created_at',
                    'closed_at', 'deleted_at')
    list_filter = ('status',)
    search_fields = ('report__title', 'notes')
    autocomplete_fields = ('report', 'assigned_by')
    readonly_fields = ('created_at', 'updated_at', 'deleted_at')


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