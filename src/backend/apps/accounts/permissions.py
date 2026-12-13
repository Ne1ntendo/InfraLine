from rest_framework.permissions import BasePermission

from .models import UserRole


class HasRole(BasePermission):
    role = None

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == self.role)


class IsRequester(HasRole):
    role = UserRole.REQUESTER


class IsTechnician(HasRole):
    role = UserRole.TECHNICIAN


class IsAdministrator(HasRole):
    role = UserRole.ADMINISTRATOR

class IsTechnicianOrAdministrator(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role in (
            UserRole.TECHNICIAN, UserRole.ADMINISTRATOR))