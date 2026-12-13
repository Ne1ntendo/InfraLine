from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'full_name', 'role', 'status', 'is_staff')
    list_filter = ('role', 'status', 'is_staff')
    search_fields = ('username', 'email', 'full_name')
    readonly_fields = ('is_active',)
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Profile', {'fields': ('full_name', 'email')}),
        ('Access', {'fields': ('role', 'status', 'is_active', 'is_staff',
                               'is_superuser', 'groups', 'user_permissions')}),
        ('Dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Profile', {'fields': ('full_name', 'email', 'role', 'status')}),
    )

    def has_delete_permission(self, request, obj=None):
        return False  # NFR-06: deactivate accounts instead of deleting them