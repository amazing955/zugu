from rest_framework.permissions import BasePermission


class IsTripPassenger(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'PASSENGER')


class IsTripRider(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'RIDER')


class IsTripParticipant(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_staff or request.user.is_superuser:
            return True
        passenger = getattr(request.user, 'passenger_profile', None)
        rider = getattr(request.user, 'rider_profile', None)
        return bool(
            (passenger and obj.passenger_id == passenger.id)
            or (rider and obj.rider_id == rider.id)
        )


class IsAuthorizedAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser))
