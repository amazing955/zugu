from django.db.models.signals import post_save
from django.dispatch import receiver

from passengers.models import PassengerProfile
from riders.models import RiderProfile

from .services import ensure_identification


@receiver(post_save, sender=RiderProfile)
def ensure_rider_identification(sender, instance, created, **kwargs):
    if instance.user.role == 'RIDER':
        ensure_identification(instance.user, 'RIDER', notify=created)


@receiver(post_save, sender=PassengerProfile)
def ensure_passenger_identification(sender, instance, created, **kwargs):
    if instance.user.role == 'PASSENGER':
        ensure_identification(instance.user, 'PASSENGER', notify=created)
