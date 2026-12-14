from django.contrib import admin

from .models import DeviceToken, Notification, NotificationDelivery, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'recipient', 'title', 'notification_type',
        'priority', 'is_read', 'is_archived', 'created_at',
    )
    list_filter = ('notification_type', 'priority', 'is_read', 'is_archived', 'created_at')
    search_fields = ('recipient__username', 'recipient__phone_number', 'title', 'message')
    readonly_fields = ('created_at', 'updated_at', 'read_at')


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'in_app_enabled', 'push_enabled', 'trip_updates_enabled', 'safety_alerts_enabled')
    search_fields = ('user__username', 'user__phone_number')


@admin.register(DeviceToken)
class DeviceTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'platform', 'device_name', 'is_active', 'last_used_at', 'created_at')
    list_filter = ('platform', 'is_active', 'created_at')
    search_fields = ('user__username', 'user__phone_number', 'device_name')
    exclude = ('device_token',)
    readonly_fields = ('user', 'platform', 'device_name', 'is_active', 'last_used_at', 'created_at', 'updated_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(NotificationDelivery)
class NotificationDeliveryAdmin(admin.ModelAdmin):
    list_display = ('notification', 'channel', 'status', 'attempts', 'sent_at', 'created_at')
    list_filter = ('channel', 'status', 'created_at')
    search_fields = ('notification__recipient__username', 'notification__title', 'error_message')
    readonly_fields = ('notification', 'channel', 'status', 'attempts', 'error_message', 'sent_at', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
