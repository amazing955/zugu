from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):

    ROLE_CHOICES = (
        ('PASSENGER', 'Passenger'),
        ('RIDER', 'Rider'),
        ('ADMIN', 'Admin'),
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='PASSENGER'
    )

    phone_number = models.CharField(
        max_length=15,
        unique=True,
        null=True,
        blank=True
    )

    google_id = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
    )

    profile_photo = models.ImageField(
        upload_to='profiles/',
        null=True,
        blank=True
    )

    is_verified = models.BooleanField(default=False)
    phone_number_verified_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.username} - {self.role}"


class PhoneVerification(models.Model):
    phone_number = models.CharField(max_length=15, unique=True)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    last_sent_at = models.DateTimeField()
    send_window_started_at = models.DateTimeField()
    sends_in_window = models.PositiveSmallIntegerField(default=1)
    failed_attempts = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f"Phone verification for {self.phone_number}"