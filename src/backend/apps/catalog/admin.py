from django.contrib import admin

from .models import Location, Tag


class NoDeleteAdmin(admin.ModelAdmin):
    def has_delete_permission(self, request, obj=None):
        return False  # NFR-06: deactivate instead of deleting


@admin.register(Location)
class LocationAdmin(NoDeleteAdmin):
    list_display = ('__str__', 'name', 'parent', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name',)
    autocomplete_fields = ('parent',)
    actions = None  # also removes the bulk "delete selected" action


@admin.register(Tag)
class TagAdmin(NoDeleteAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)
    actions = None
