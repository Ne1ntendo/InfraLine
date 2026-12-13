from django.contrib import admin

from apps.common.admin import NoDeleteAdmin

from .models import WorkOrder


@admin.register(WorkOrder)
class WorkOrderAdmin(NoDeleteAdmin):
    list_display = ('id', 'report', 'assigned_by', 'status', 'created_at',
                    'closed_at', 'deleted_at')
    list_filter = ('status',)
    search_fields = ('report__title', 'notes')
    autocomplete_fields = ('report', 'assigned_by')
    readonly_fields = ('created_at', 'updated_at', 'deleted_at')