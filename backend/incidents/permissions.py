from rest_framework.permissions import BasePermission


class IsIncidentAdministrator(BasePermission):
    message = 'Administrator access is required.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_staff or request.user.is_superuser)
        )


class IsReporterOrAdministrator(BasePermission):
    message = 'This incident is not available to your account.'

    def has_object_permission(self, request, view, obj):
        incident = getattr(obj, 'incident', obj)
        return bool(
            request.user.is_staff
            or request.user.is_superuser
            or incident.reported_by_id == request.user.pk
        )
