from rest_framework.permissions import BasePermission


class IsPassenger(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and request.user.role == 'PASSENGER'
        )


class IsPassengerOwner(BasePermission):
    def has_object_permission(self, request, view, obj):
        passenger = getattr(obj, 'passenger', obj)
        if hasattr(passenger, 'user'):
            return passenger.user_id == request.user.id
        return False


class IsAdminOrAuthorizedStaff(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and (request.user.is_staff or request.user.is_superuser)
        )
