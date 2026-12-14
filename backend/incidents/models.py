import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.utils import timezone

from passengers.models import PassengerProfile
from riders.models import RiderProfile
from trips.models import Trip

from .storage import IncidentPrivateStorage


def evidence_upload_path(instance, filename):
    extension = filename.rsplit('.', 1)[-1].lower()
    return f'incidents/{instance.incident_id}/{uuid.uuid4().hex}.{extension}'


class Incident(models.Model):
    TYPE_CHOICES = (
        ('THEFT', 'Theft'),
        ('ROBBERY', 'Robbery'),
        ('ASSAULT', 'Assault'),
        ('HARASSMENT', 'Harassment'),
        ('FRAUD', 'Fraud'),
        ('MOTORCYCLE_THEFT', 'Motorcycle theft'),
        ('PROPERTY_DAMAGE', 'Property damage'),
        ('UNSAFE_RIDING', 'Unsafe riding'),
        ('ACCIDENT', 'Accident'),
        ('THREATS', 'Threats'),
        ('OTHER', 'Other'),
    )
    CATEGORY_CHOICES = (
        ('PERSONAL_SAFETY', 'Personal safety'),
        ('PROPERTY', 'Property'),
        ('TRAFFIC', 'Traffic'),
        ('FINANCIAL', 'Financial'),
        ('CONDUCT', 'Conduct'),
        ('OTHER', 'Other'),
    )
    ROLE_CHOICES = (('RIDER', 'Rider'), ('PASSENGER', 'Passenger'))
    SEVERITY_CHOICES = (
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    )
    STATUS_CHOICES = (
        ('SUBMITTED', 'Submitted'),
        ('UNDER_REVIEW', 'Under review'),
        ('INVESTIGATING', 'Investigating'),
        ('AWAITING_INFORMATION', 'Awaiting information'),
        ('RESOLVED', 'Resolved'),
        ('REJECTED', 'Rejected'),
        ('CLOSED', 'Closed'),
    )

    incident_reference = models.CharField(max_length=32, unique=True, editable=False, blank=True, null=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='reported_incidents',
    )
    reporter_role = models.CharField(max_length=12, choices=ROLE_CHOICES)
    incident_type = models.CharField(max_length=24, choices=TYPE_CHOICES)
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, default='OTHER')
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default='MEDIUM')
    description = models.TextField(max_length=5000)
    incident_at = models.DateTimeField()
    location_description = models.CharField(max_length=500, blank=True)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    trip = models.ForeignKey(Trip, on_delete=models.SET_NULL, null=True, blank=True, related_name='incidents')
    reported_rider = models.ForeignKey(
        RiderProfile, on_delete=models.PROTECT, null=True, blank=True, related_name='reported_incidents',
    )
    reported_passenger = models.ForeignKey(
        PassengerProfile, on_delete=models.PROTECT, null=True, blank=True, related_name='reported_incidents',
    )
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default='SUBMITTED')
    assigned_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_incidents',
    )
    resolution_summary = models.TextField(blank=True, max_length=5000)
    reporter_status_message = models.TextField(blank=True, max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-created_at',)
        indexes = [
            models.Index(fields=('status', 'created_at')),
            models.Index(fields=('severity', 'created_at')),
            models.Index(fields=('reporter_role', 'created_at')),
            models.Index(fields=('incident_type', 'created_at')),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        reporter_role='PASSENGER',
                        reported_rider__isnull=False,
                        reported_passenger__isnull=True,
                    )
                    | models.Q(
                        reporter_role='RIDER',
                        reported_rider__isnull=True,
                        reported_passenger__isnull=False,
                    )
                ),
                name='incident_reporter_role_matches_party',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(latitude__isnull=True, longitude__isnull=True)
                    | models.Q(latitude__isnull=False, longitude__isnull=False)
                ),
                name='incident_coordinates_both_or_none',
            ),
            models.CheckConstraint(
                condition=models.Q(latitude__isnull=True) | models.Q(latitude__gte=-90, latitude__lte=90),
                name='incident_latitude_in_range',
            ),
            models.CheckConstraint(
                condition=models.Q(longitude__isnull=True) | models.Q(longitude__gte=-180, longitude__lte=180),
                name='incident_longitude_in_range',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.incident_reference:
            return super().save(*args, **kwargs)
        using = kwargs.get('using')
        with transaction.atomic(using=using):
            super().save(*args, **kwargs)
            self.incident_reference = f'ZUG-INC-{timezone.now().year}-{self.pk:06d}'
            super().save(update_fields=['incident_reference'], using=using)

    def __str__(self):
        return self.incident_reference or f'Incident {self.pk}'


class IncidentEvidence(models.Model):
    TYPE_CHOICES = (('IMAGE', 'Image'), ('DOCUMENT', 'Document'))
    STATUS_CHOICES = (
        ('PENDING', 'Pending review'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    )

    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name='evidence')
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='incident_evidence',
    )
    information_request = models.ForeignKey(
        'IncidentInformationRequest',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='evidence',
    )
    file = models.FileField(storage=IncidentPrivateStorage(), upload_to=evidence_upload_path)
    evidence_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    content_type = models.CharField(max_length=100)
    file_size = models.PositiveBigIntegerField()
    description = models.CharField(max_length=500, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    verification_status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_incident_evidence',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True, max_length=2000)

    class Meta:
        ordering = ('uploaded_at',)


class IncidentStatusHistory(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name='status_history')
    previous_status = models.CharField(max_length=24, blank=True)
    new_status = models.CharField(max_length=24, choices=Incident.STATUS_CHOICES)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='incident_status_changes',
    )
    reason = models.TextField(blank=True, max_length=2000)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('timestamp',)


class IncidentActivity(models.Model):
    ACTIVITY_CHOICES = (
        ('SUBMITTED', 'Incident submitted'),
        ('EVIDENCE_UPLOADED', 'Evidence uploaded'),
        ('ADMIN_ASSIGNED', 'Administrator assigned'),
        ('INVESTIGATION_STARTED', 'Investigation started'),
        ('INFORMATION_REQUESTED', 'Additional information requested'),
        ('INFORMATION_SUBMITTED', 'Additional information submitted'),
        ('EVIDENCE_REVIEWED', 'Evidence reviewed'),
        ('RESOLVED', 'Incident resolved'),
        ('REJECTED', 'Incident rejected'),
        ('CLOSED', 'Incident closed'),
    )
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name='activities')
    activity_type = models.CharField(max_length=32, choices=ACTIVITY_CHOICES)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='incident_activities',
    )
    summary = models.CharField(max_length=500)
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('created_at',)


class IncidentInformationRequest(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name='information_requests')
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='incident_information_requests',
    )
    request_text = models.TextField(max_length=3000)
    requested_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField(null=True, blank=True)
    response_text = models.TextField(blank=True, max_length=5000)
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='incident_information_responses',
    )
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-requested_at',)
