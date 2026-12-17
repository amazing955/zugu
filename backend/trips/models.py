from django.conf import settings
from django.db import models
from django.utils import timezone

from passengers.models import PassengerProfile
from riders.models import RiderProfile, Motorcycle


class Trip(models.Model):
    STATUS_CHOICES = (
        ('REQUESTED', 'Requested'),
        ('ACCEPTED', 'Accepted'),
        ('ARRIVED', 'Arrived'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
        ('EXPIRED', 'Expired'),
    )

    trip_id = models.CharField(max_length=30, unique=True, editable=False)
    passenger = models.ForeignKey(PassengerProfile, on_delete=models.PROTECT, related_name='trips')
    rider = models.ForeignKey(RiderProfile, on_delete=models.PROTECT, related_name='trips', null=True, blank=True)
    motorcycle = models.ForeignKey(Motorcycle, on_delete=models.PROTECT, related_name='trips', null=True, blank=True)

    pickup_location = models.TextField()
    pickup_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    pickup_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    destination_location = models.TextField()
    destination_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    destination_longitude = models.DecimalField(max_digits=9, decimal_places=6)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='REQUESTED')
    estimated_distance_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    actual_distance_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    estimated_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    actual_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    estimated_fare = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    final_fare = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default='UGX')
    passenger_notes = models.TextField(blank=True)
    ride_category = models.CharField(
        max_length=20,
        choices=(('BODA', 'ZUGU Boda'),),
        default='BODA',
    )
    payment_method = models.CharField(
        max_length=20,
        choices=(('CASH', 'Cash'), ('MTN_MOMO', 'MTN Mobile Money'), ('AIRTEL_MONEY', 'Airtel Money')),
        default='CASH',
    )
    scheduled_for = models.DateTimeField(null=True, blank=True)
    dispatch_notified_at = models.DateTimeField(null=True, blank=True)
    promo_code = models.CharField(max_length=30, blank=True)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    requested_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cancelled_trips',
    )
    cancellation_reason = models.TextField(blank=True)

    pin_hash = models.CharField(max_length=128, blank=True, editable=False)
    pin_attempts = models.PositiveSmallIntegerField(default=0)
    pin_expires_at = models.DateTimeField(null=True, blank=True)
    pin_verified = models.BooleanField(default=False)

    def __str__(self):
        return self.trip_id


class TripLocation(models.Model):
    SOURCE_CHOICES = (('RIDER', 'Rider'), ('PASSENGER', 'Passenger'))

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='locations')
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default='RIDER', db_index=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    accuracy = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    speed = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    recorded_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('recorded_at',)


class TripStatusHistory(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='history')
    previous_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    reason = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-timestamp',)


class FareCorrection(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='fare_corrections')
    previous_fare = models.DecimalField(max_digits=12, decimal_places=2)
    corrected_fare = models.DecimalField(max_digits=12, decimal_places=2)
    corrected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    reason = models.TextField()
    corrected_at = models.DateTimeField(auto_now_add=True)


class TripPayment(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
        ('REFUNDED', 'Refunded'),
    )
    trip = models.OneToOneField(Trip, on_delete=models.PROTECT, related_name='payment')
    method = models.CharField(max_length=20, choices=Trip._meta.get_field('payment_method').choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='UGX')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='PENDING')
    provider_reference = models.CharField(max_length=100, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class TripRating(models.Model):
    trip = models.OneToOneField(Trip, on_delete=models.CASCADE, related_name='rating')
    passenger = models.ForeignKey(PassengerProfile, on_delete=models.PROTECT, related_name='trip_ratings')
    rider = models.ForeignKey(RiderProfile, on_delete=models.PROTECT, related_name='received_ratings')
    score = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return f'{self.trip.trip_id}: {self.score}/5'


class PromoCode(models.Model):
    code = models.CharField(max_length=30, unique=True)
    description = models.CharField(max_length=255, blank=True)
    discount_percent = models.PositiveSmallIntegerField(default=0)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    max_discount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    minimum_fare = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    usage_count = models.PositiveIntegerField(default=0)
    starts_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.code


class TripDecline(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='declines')
    rider = models.ForeignKey(RiderProfile, on_delete=models.CASCADE, related_name='trip_declines')
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('trip', 'rider'), name='unique_trip_decline_per_rider'),
        ]
        ordering = ('-created_at',)

    def __str__(self):
        return f'{self.rider_id} declined {self.trip.trip_id}'


class TripMessage(models.Model):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='trip_messages')
    body = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('created_at', 'id')
        indexes = [models.Index(fields=('trip', 'created_at'), name='trip_msg_trip_created_idx')]

    def __str__(self):
        return f'{self.trip.trip_id} · {self.sender_id}'
