from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import (
    EmergencyActivity,
    EmergencyAlert,
    EmergencyContactNotification,
    EmergencyLocationUpdate,
)
from .services.emergency_service import transition_emergency


class ReadOnlyEmergencyModelAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)


@admin.register(EmergencyAlert)
class EmergencyAlertAdmin(ReadOnlyEmergencyModelAdmin):
    list_display = (
        'emergency_reference', 'category', 'status', 'priority',
        'reporter', 'assigned_admin', 'triggered_at',
    )
    list_filter = ('status', 'priority', 'category', 'created_at')
    search_fields = (
        'emergency_reference', 'reporter__username', 'trip__trip_id',
        'assigned_admin__username',
    )
    ordering = ('-created_at',)
    actions = ('acknowledge_active', 'mark_responding')

    @admin.action(description='Acknowledge selected active emergencies')
    def acknowledge_active(self, request, queryset):
        self._transition_selected(request, queryset, 'ACKNOWLEDGED')

    @admin.action(description='Mark selected acknowledged emergencies as responding')
    def mark_responding(self, request, queryset):
        self._transition_selected(request, queryset, 'RESPONDING')

    def _transition_selected(self, request, queryset, action):
        updated = 0
        for emergency in queryset:
            try:
                transition_emergency(emergency, request.user, action)
            except ValidationError as exc:
                self.message_user(
                    request,
                    f'{emergency.emergency_reference} was not changed: {exc}',
                    level=messages.ERROR,
                )
            except PermissionError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)
            else:
                updated += 1
        if updated:
            self.message_user(request, f'{updated} emergency alert(s) updated.')


@admin.register(EmergencyActivity)
class EmergencyActivityAdmin(ReadOnlyEmergencyModelAdmin):
    list_display = ('emergency', 'action', 'actor', 'previous_status', 'new_status', 'timestamp')
    list_filter = ('action', 'new_status', 'timestamp')
    search_fields = ('emergency__emergency_reference', 'actor__username')
    ordering = ('-timestamp',)


@admin.register(EmergencyLocationUpdate)
class EmergencyLocationUpdateAdmin(ReadOnlyEmergencyModelAdmin):
    list_display = ('emergency', 'source', 'recorded_at', 'created_at')
    list_filter = ('source', 'recorded_at')
    search_fields = ('emergency__emergency_reference',)
    ordering = ('-recorded_at',)


@admin.register(EmergencyContactNotification)
class EmergencyContactNotificationAdmin(ReadOnlyEmergencyModelAdmin):
    list_display = (
        'emergency', 'contact_name', 'notification_channel',
        'delivery_status', 'attempt_at', 'delivered_at',
    )
    list_filter = ('notification_channel', 'delivery_status', 'attempt_at')
    search_fields = ('emergency__emergency_reference', 'contact_name', 'contact_phone_number')
    ordering = ('-attempt_at',)
    list_select_related = ('emergency',)
