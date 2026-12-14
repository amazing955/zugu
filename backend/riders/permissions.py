from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsRider(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'RIDER')


class IsVerifiedRider(IsRider):
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        profile = getattr(request.user, 'rider_profile', None)
        return bool(profile and profile.status == 'VERIFIED' and profile.account_status == 'ACTIVE')


class IsZuguAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and (request.user.role == 'ADMIN' or request.user.is_staff)
        )


class IsRiderOwner(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        profile = getattr(obj, 'rider', None)
        if profile is None:
            profile = obj if hasattr(obj, 'user') else None
        if profile is not None and hasattr(profile, 'user'):
            return profile.user_id == request.user.id
        return False
