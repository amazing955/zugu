from rest_framework.permissions import BasePermission


class IsEmergencyAdministrator(BasePermission):
    message = 'Emergency administrator access is required.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_staff or request.user.is_superuser)
        )
