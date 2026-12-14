from django.conf import settings
from django.db import models, transaction

from passengers.models import PassengerProfile
from riders.models import RiderProfile
from trips.models import Trip


class IdentificationProfile(models.Model):
    TYPE_CHOICES = (('RIDER', 'Rider'), ('PASSENGER', 'Passenger'))

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='identification_profile',
    )
    identification_number = models.CharField(max_length=24, unique=True, blank=True, null=True, editable=False)
    identification_type = models.CharField(max_length=12, choices=TYPE_CHOICES)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at',)

    def save(self, *args, **kwargs):
        if self.identification_number:
            return super().save(*args, **kwargs)
        using = kwargs.get('using')
        with transaction.atomic(using=using):
            super().save(*args, **kwargs)
            prefix = 'ZUG-RID' if self.identification_type == 'RIDER' else 'ZUG-PAS'
            self.identification_number = f'{prefix}-{self.pk:06d}'
            super().save(update_fields=['identification_number'], using=using)

    @property
    def qr_reference(self):
        return self.qr_references.filter(is_active=True).order_by('-created_at').first()

    def __str__(self):
        return self.identification_number or f'Identification {self.pk}'


class QRReference(models.Model):
    identification = models.ForeignKey(
        IdentificationProfile,
        on_delete=models.PROTECT,
        related_name='qr_references',
    )
    reference = models.CharField(max_length=64, unique=True, editable=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='revoked_qr_references',
    )
    revocation_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ('-created_at',)
        indexes = [models.Index(fields=('identification', 'is_active'))]
        constraints = [
            models.UniqueConstraint(
                fields=('identification',),
                condition=models.Q(is_active=True),
                name='one_active_qr_per_identification',
            ),
        ]

    def __str__(self):
        return f'{self.identification_id}:{"active" if self.is_active else "revoked"}'


class IdentificationLog(models.Model):
    IDENTIFICATION_TYPE_CHOICES = (
        ('RIDER', 'Rider'),
        ('PASSENGER', 'Passenger'),
        ('UNKNOWN', 'Unknown'),
    )
    RESULT_CHOICES = (
        ('VALID_AND_VERIFIED', 'Valid and verified'),
        ('VALID_BUT_PENDING', 'Valid but pending'),
        ('VALID_BUT_UNVERIFIED', 'Valid but unverified'),
        ('SUSPENDED', 'Suspended'),
        ('INACTIVE', 'Inactive'),
        ('REVOKED_QR', 'Revoked QR'),
        ('INVALID_QR', 'Invalid QR'),
        ('NOT_FOUND', 'Not found'),
        ('MISMATCH', 'Identity mismatch'),
    )
    METHOD_CHOICES = (('QR_SCAN', 'QR scan'), ('TRIP_QR', 'Trip QR scan'), ('ADMIN', 'Administrator action'))

    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='identification_logs',
    )
    scanned_identification = models.ForeignKey(
        IdentificationProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='scan_logs',
    )
    associated_trip = models.ForeignKey(
        Trip,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='identification_logs',
    )
    identification_type = models.CharField(max_length=12, choices=IDENTIFICATION_TYPE_CHOICES, default='UNKNOWN')
    outcome = models.CharField(max_length=24, choices=RESULT_CHOICES)
    verification_method = models.CharField(max_length=12, choices=METHOD_CHOICES, default='QR_SCAN')
    metadata = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-timestamp',)
        indexes = [
            models.Index(fields=('initiated_by', 'timestamp')),
            models.Index(fields=('associated_trip', 'timestamp')),
            models.Index(fields=('outcome', 'timestamp')),
        ]

    def __str__(self):
        return f'{self.identification_type}: {self.outcome}'


class TripIdentityVerification(models.Model):
    RESULT_CHOICES = (
        ('MATCH', 'Identity matched'),
        ('VALID_BUT_PENDING', 'Identity matched, verification pending'),
        ('VALID_BUT_UNVERIFIED', 'Identity matched, not verified'),
        ('MISMATCH', 'Identity mismatch'),
        ('SUSPENDED', 'Suspended'),
        ('INACTIVE', 'Inactive'),
        ('REVOKED_QR', 'Revoked QR'),
        ('INVALID_QR', 'Invalid QR'),
        ('NOT_FOUND', 'Not found'),
    )
    METHOD_CHOICES = (('QR_SCAN', 'QR scan'),)

    trip = models.ForeignKey(Trip, on_delete=models.PROTECT, related_name='identity_verifications')
    verified_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='trip_identity_checks',
    )
    scanned_identification = models.ForeignKey(
        IdentificationProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='trip_verifications',
    )
    expected_participant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='expected_trip_identity_checks',
    )
    verification_result = models.CharField(max_length=24, choices=RESULT_CHOICES)
    identity_matches = models.BooleanField(default=False)
    verification_method = models.CharField(max_length=12, choices=METHOD_CHOICES, default='QR_SCAN')
    session_reference = models.CharField(max_length=100, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('timestamp',)
        indexes = [
            models.Index(fields=('trip', 'timestamp')),
            models.Index(fields=('verified_user', 'timestamp')),
            models.Index(fields=('trip', 'verification_result')),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=('trip', 'verified_user'),
                condition=models.Q(verification_result='MATCH', identity_matches=True),
                name='one_successful_identity_check_per_trip_user',
            ),
        ]

    def __str__(self):
        return f'{self.trip_id}: {self.verification_result}'
