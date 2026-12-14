from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from trips.models import Trip


class EmergencyAlert(models.Model):
    CATEGORY_CHOICES = (
        ('ROBBERY', 'Robbery'),
        ('ASSAULT', 'Assault'),
        ('ACCIDENT', 'Accident'),
        ('MOTORCYCLE_THEFT', 'Motorcycle theft'),
        ('MEDICAL', 'Medical emergency'),
        ('THREAT', 'Threat'),
        ('DISAPPEARANCE', 'Disappearance'),
        ('OTHER', 'Other'),
    )
    STATUS_CHOICES = (
        ('ACTIVE', 'Active'),
        ('ACKNOWLEDGED', 'Acknowledged'),
        ('RESPONDING', 'Responding'),
        ('RESOLVED', 'Resolved'),
        ('FALSE_ALARM', 'False alarm'),
        ('CANCELLED', 'Cancelled'),
    )
    PRIORITY_CHOICES = (
        ('CRITICAL', 'Critical'),
        ('HIGH', 'High'),
        ('MEDIUM', 'Medium'),
    )

    emergency_reference = models.CharField(max_length=32, unique=True, editable=False, blank=True, null=True)
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='emergency_alerts',
    )
    trip = models.ForeignKey(
        Trip,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='emergency_alerts',
    )
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, default='OTHER')
    description = models.TextField(max_length=2000, blank=True)
    cannot_safely_provide_details = models.BooleanField(default=False)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    location_accuracy = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100000)],
    )
    last_known_location_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='ACTIVE')
    priority = models.CharField(max_length=8, choices=PRIORITY_CHOICES, default='CRITICAL')
    triggered_at = models.DateTimeField(default=timezone.now)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    assigned_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_emergency_alerts',
    )
    resolution_notes = models.TextField(max_length=5000, blank=True)
    false_alarm_reason = models.TextField(max_length=2000, blank=True)
    idempotency_key = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at',)
        indexes = [
            models.Index(fields=('status', 'created_at')),
            models.Index(fields=('reporter', 'created_at')),
            models.Index(fields=('trip', 'created_at')),
            models.Index(fields=('priority', 'created_at')),
            models.Index(fields=('category', 'created_at')),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(latitude__isnull=True, longitude__isnull=True)
                    | models.Q(latitude__isnull=False, longitude__isnull=False)
                ),
                name='emergency_alert_coordinates_pair',
            ),
            models.CheckConstraint(
                condition=models.Q(latitude__isnull=True) | models.Q(latitude__gte=-90, latitude__lte=90),
                name='emergency_alert_latitude_range',
            ),
            models.CheckConstraint(
                condition=models.Q(longitude__isnull=True) | models.Q(longitude__gte=-180, longitude__lte=180),
                name='emergency_alert_longitude_range',
            ),
            models.UniqueConstraint(
                fields=('reporter', 'idempotency_key'),
                condition=models.Q(idempotency_key__isnull=False),
                name='emergency_reporter_idempotency_unique',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.emergency_reference:
            return super().save(*args, **kwargs)
        using = kwargs.get('using')
        with transaction.atomic(using=using):
            super().save(*args, **kwargs)
            self.emergency_reference = f'ZUG-SOS-{self.pk:06d}'
            super().save(update_fields=['emergency_reference'], using=using)

    def __str__(self):
        return self.emergency_reference or f'Emergency {self.pk}'


class EmergencyLocationUpdate(models.Model):
    SOURCE_CHOICES = (
        ('GPS', 'GPS'),
        ('LAST_KNOWN', 'Last known trip location'),
        ('OTHER', 'Other'),
    )

    emergency = models.ForeignKey(
        EmergencyAlert,
        on_delete=models.PROTECT,
        related_name='locations',
    )
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    accuracy = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100000)],
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    source = models.CharField(max_length=12, choices=SOURCE_CHOICES, default='GPS')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('recorded_at',)
        indexes = [models.Index(fields=('emergency', 'recorded_at'))]

    def __str__(self):
        return f'{self.emergency_id} location at {self.recorded_at}'


class EmergencyContactNotification(models.Model):
    CHANNEL_CHOICES = (
        ('SMS', 'SMS'),
        ('PUSH', 'Push'),
        ('OTHER', 'Other'),
    )
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
    )

    emergency = models.ForeignKey(
        EmergencyAlert,
        on_delete=models.PROTECT,
        related_name='contact_notifications',
    )
    contact_key = models.CharField(max_length=64)
    contact_name = models.CharField(max_length=150, blank=True)
    contact_phone_number = models.CharField(max_length=32, blank=True)
    contact_relationship = models.CharField(max_length=100, blank=True)
    notification_channel = models.CharField(max_length=8, choices=CHANNEL_CHOICES, default='OTHER')
    delivery_status = models.CharField(max_length=8, choices=STATUS_CHOICES, default='PENDING')
    provider_reference = models.CharField(max_length=255, blank=True)
    error_message = models.CharField(max_length=500, blank=True)
    attempt_at = models.DateTimeField(default=timezone.now)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('attempt_at',)
        constraints = [
            models.UniqueConstraint(
                fields=('emergency', 'contact_key', 'notification_channel'),
                name='emergency_contact_channel_unique',
            ),
        ]
        indexes = [models.Index(fields=('delivery_status', 'attempt_at'))]

    def __str__(self):
        return f'{self.emergency_id} contact notification ({self.delivery_status})'


class EmergencyActivity(models.Model):
    ACTION_CHOICES = (
        ('TRIGGERED', 'Emergency triggered'),
        ('LOCATION_UPDATED', 'Location updated'),
        ('ACKNOWLEDGED', 'Emergency acknowledged'),
        ('RESPONDING', 'Response started'),
        ('RESOLVED', 'Emergency resolved'),
        ('FALSE_ALARM', 'Marked false alarm'),
        ('CANCELLED', 'Emergency cancelled'),
        ('ASSIGNED', 'Emergency assigned'),
    )

    emergency = models.ForeignKey(
        EmergencyAlert,
        on_delete=models.PROTECT,
        related_name='activities',
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='emergency_activities',
    )
    action = models.CharField(max_length=24, choices=ACTION_CHOICES)
    description = models.CharField(max_length=1000, blank=True)
    previous_status = models.CharField(max_length=16, blank=True)
    new_status = models.CharField(max_length=16, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('timestamp',)
        indexes = [
            models.Index(fields=('emergency', 'timestamp')),
            models.Index(fields=('action', 'timestamp')),
        ]

    def __str__(self):
        return f'{self.emergency_id}: {self.action}'
