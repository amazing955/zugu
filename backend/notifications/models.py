from django.conf import settings
from django.db import models
from django.utils import timezone

from trips.models import Trip


class Notification(models.Model):
    TYPE_CHOICES = (
        ('TRIP_REQUEST', 'Trip request'),
        ('TRIP_ACCEPTED', 'Trip accepted'),
        ('RIDER_ARRIVED', 'Rider arrived'),
        ('TRIP_STARTED', 'Trip started'),
        ('TRIP_COMPLETED', 'Trip completed'),
        ('TRIP_CANCELLED', 'Trip cancelled'),
        ('TRIP_UPDATED', 'Trip updated'),
        ('TRIP_EXPIRED', 'Trip expired'),
        ('VERIFICATION_APPROVED', 'Verification approved'),
        ('VERIFICATION_REJECTED', 'Verification rejected'),
        ('ACCOUNT_SUSPENDED', 'Account suspended'),
        ('ACCOUNT_REINSTATED', 'Account reinstated'),
        ('EMERGENCY_ALERT', 'Emergency alert'),
        ('INCIDENT_REPORTED', 'Incident reported'),
        ('INCIDENT_ASSIGNED', 'Incident assigned'),
        ('INCIDENT_STATUS_UPDATED', 'Incident status updated'),
        ('INCIDENT_INFORMATION_REQUESTED', 'Incident information requested'),
        ('INCIDENT_INFORMATION_SUBMITTED', 'Incident information submitted'),
        ('INCIDENT_EVIDENCE_REVIEWED', 'Incident evidence reviewed'),
        ('INCIDENT_RESOLVED', 'Incident resolved'),
        ('INCIDENT_REJECTED', 'Incident rejected'),
        ('INCIDENT_CLOSED', 'Incident closed'),
        ('IDENTIFICATION_QR_UPDATED', 'Identification QR updated'),
        ('IDENTIFICATION_COMPLETED', 'Trip identity check completed'),
        ('IDENTITY_MISMATCH', 'Trip identity mismatch'),
        ('SAFETY_ALERT', 'Safety alert'),
        ('SYSTEM_ANNOUNCEMENT', 'System announcement'),
        ('GENERAL', 'General'),
    )
    PRIORITY_CHOICES = (
        ('LOW', 'Low'),
        ('NORMAL', 'Normal'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    title = models.CharField(max_length=180)
    message = models.TextField(max_length=2000)
    notification_type = models.CharField(max_length=32, choices=TYPE_CHOICES, default='GENERAL')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='NORMAL')
    related_trip = models.ForeignKey(
        Trip,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications',
    )
    data = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    is_archived = models.BooleanField(default=False)
    deduplication_key = models.CharField(max_length=160, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at',)
        indexes = [
            models.Index(fields=('recipient', 'is_read', '-created_at')),
            models.Index(fields=('recipient', 'is_archived', '-created_at')),
            models.Index(fields=('notification_type', 'created_at')),
        ]

    def __str__(self):
        return f"{self.recipient_id}: {self.title}"


class NotificationPreference(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notification_preferences',
    )
    in_app_enabled = models.BooleanField(default=True)
    push_enabled = models.BooleanField(default=True)
    trip_updates_enabled = models.BooleanField(default=True)
    safety_alerts_enabled = models.BooleanField(default=True)
    verification_updates_enabled = models.BooleanField(default=True)
    marketing_enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class DeviceToken(models.Model):
    PLATFORM_CHOICES = (
        ('ANDROID', 'Android'),
        ('IOS', 'iOS'),
        ('WEB', 'Web'),
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='device_tokens')
    device_token = models.TextField(unique=True)
    platform = models.CharField(max_length=10, choices=PLATFORM_CHOICES)
    device_name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user_id} - {self.platform} device"


class NotificationDelivery(models.Model):
    CHANNEL_CHOICES = (
        ('IN_APP', 'In-app'),
        ('WEBSOCKET', 'WebSocket'),
        ('PUSH', 'Push'),
    )
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
        ('SKIPPED', 'Skipped'),
    )
    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name='deliveries',
    )
    channel = models.CharField(max_length=12, choices=CHANNEL_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    attempts = models.PositiveSmallIntegerField(default=0)
    error_message = models.CharField(max_length=255, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('notification', 'channel'), name='unique_notification_delivery_channel'),
        ]

    def mark_sent(self):
        self.status = 'SENT'
        self.sent_at = timezone.now()
        self.error_message = ''
        self.save(update_fields=['status', 'sent_at', 'error_message'])
