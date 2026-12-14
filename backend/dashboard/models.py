from django.conf import settings
from django.db import models


class AdminAuditLog(models.Model):
    administrator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='dashboard_audit_logs',
    )
    action = models.CharField(max_length=100)
    target_model = models.CharField(max_length=100)
    target_object_id = models.CharField(max_length=100)
    description = models.CharField(max_length=1000)
    previous_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-timestamp',)
        indexes = [
            models.Index(fields=('administrator', 'timestamp')),
            models.Index(fields=('action', 'timestamp')),
            models.Index(fields=('target_model', 'target_object_id')),
        ]

    def __str__(self):
        return f'{self.administrator_id}: {self.action}'
