from rest_framework.permissions import BasePermission


class IsDashboardAdministrator(BasePermission):
    message = 'Dashboard administrator access is required.'

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.role == 'ADMIN' or user.is_staff or user.is_superuser)
        )
