from django.db import models
from django.conf import settings


class RiderProfile(models.Model):

    RIDER_STATUS = (
        ('PENDING', 'Pending Verification'),
        ('UNDER_REVIEW', 'Under Review'),
        ('VERIFIED', 'Verified'),
        ('REJECTED', 'Rejected'),
        ('SUSPENDED', 'Suspended'),
    )
    ACCOUNT_STATUS_CHOICES = (
        ('ACTIVE', 'Active'),
        ('SUSPENDED', 'Suspended'),
        ('DEACTIVATED', 'Deactivated'),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='rider_profile'
    )

    national_id = models.CharField(max_length=30, unique=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    district = models.CharField(max_length=100, blank=True)

    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)

    status = models.CharField(
        max_length=20,
        choices=RIDER_STATUS,
        default='PENDING'
    )
    account_status = models.CharField(
        max_length=20,
        choices=ACCOUNT_STATUS_CHOICES,
        default='ACTIVE'
    )
    zugu_id = models.CharField(max_length=30, unique=True, null=True, blank=True)
    submitted_for_review_at = models.DateTimeField(null=True, blank=True)
    is_online = models.BooleanField(default=False)
    last_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    last_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    last_location_at = models.DateTimeField(null=True, blank=True)

    registration_date = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.status}"


class Motorcycle(models.Model):

    OWNERSHIP_CHOICES = (
        ('OWNED', 'Owned'),
        ('LEASED', 'Leased'),
        ('BORROWED', 'Borrowed'),
    )

    rider = models.ForeignKey(
        RiderProfile,
        on_delete=models.CASCADE,
        related_name='motorcycles'
    )

    registration_number = models.CharField(max_length=20, unique=True)
    make = models.CharField(max_length=100)
    model = models.CharField(max_length=100, blank=True)
    color = models.CharField(max_length=50, blank=True)
    year = models.PositiveIntegerField(null=True, blank=True)

    ownership_type = models.CharField(
        max_length=20,
        choices=OWNERSHIP_CHOICES
    )
    photo = models.ImageField(upload_to='motorcycle_photos/', null=True, blank=True)

    is_primary = models.BooleanField(default=True)
    is_verified = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.registration_number


class RiderDocument(models.Model):

    DOCUMENT_TYPES = (
        ('NATIONAL_ID', 'National ID'),
        ('DRIVING_PERMIT', 'Driving Permit'),
        ('MOTORCYCLE_LOGBOOK', 'Motorcycle Logbook'),
        ('INSURANCE', 'Motorcycle Insurance'),
        ('OTHER', 'Other'),
    )

    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    )

    rider = models.ForeignKey(
        RiderProfile,
        on_delete=models.CASCADE,
        related_name='documents'
    )

    document_type = models.CharField(
        max_length=30,
        choices=DOCUMENT_TYPES
    )

    document_file = models.FileField(upload_to='rider_documents/', max_length=255)

    document_number = models.CharField(max_length=100, blank=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    rejection_reason = models.TextField(blank=True)

    uploaded_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_rider_documents'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.rider.user.username} - {self.document_type}"


class Verification(models.Model):

    DECISION_CHOICES = (
        ('SUBMITTED', 'Submitted'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('SUSPENDED', 'Suspended'),
        ('REINSTATED', 'Reinstated'),
    )

    rider = models.ForeignKey(
        RiderProfile,
        on_delete=models.CASCADE,
        related_name='verifications'
    )

    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rider_verifications'
    )

    decision = models.CharField(
        max_length=20,
        choices=DECISION_CHOICES
    )

    comments = models.TextField(blank=True)

    verified_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.rider.user.username} - {self.decision}"


class EmergencyContact(models.Model):
    rider = models.ForeignKey(
        RiderProfile,
        on_delete=models.CASCADE,
        related_name='emergency_contacts'
    )
    name = models.CharField(max_length=150)
    relationship = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.rider.user.username}"


class RiderAccountAction(models.Model):
    ACTION_CHOICES = (
        ('SUSPENDED', 'Suspended'),
        ('REINSTATED', 'Reinstated'),
        ('DEACTIVATED', 'Deactivated'),
        ('ACTIVATED', 'Activated'),
    )

    rider = models.ForeignKey(
        RiderProfile,
        on_delete=models.CASCADE,
        related_name='account_actions'
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    reason = models.TextField()
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='rider_account_actions'
    )
    created_at = models.DateTimeField(auto_now_add=True)