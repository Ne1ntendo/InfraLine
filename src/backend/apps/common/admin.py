from django.contrib import admin


class NoDeleteAdmin(admin.ModelAdmin):
    actions = None  # also removes the bulk "delete selected" action

    def has_delete_permission(self, request, obj=None):
        return False  # NFR-06