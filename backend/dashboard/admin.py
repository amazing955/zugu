from django.contrib import admin

from .models import AdminAuditLog


@admin.register(AdminAuditLog)
class AdminAuditLogAdmin(admin.ModelAdmin):
    list_display = (
        'timestamp', 'administrator', 'action',
        'target_model', 'target_object_id',
    )
    list_filter = ('action', 'target_model', 'timestamp')
    search_fields = (
        'administrator__username', 'action',
        'target_model', 'target_object_id', 'description',
    )
    readonly_fields = tuple(field.name for field in AdminAuditLog._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
