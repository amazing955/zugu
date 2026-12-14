from django.contrib.auth.hashers import make_password, check_password
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
import logging

from trips.models import Trip, TripStatusHistory


ACTIVE_STATUSES = ('REQUESTED', 'ACCEPTED', 'ARRIVED', 'IN_PROGRESS')
logger = logging.getLogger(__name__)


def _notify_status_change(trip_id, new_status, changed_by_id):
    try:
        trip = Trip.objects.select_related('passenger__user', 'rider__user').get(pk=trip_id)
        from notifications.services.notification_service import notify_passenger, notify_rider

        notification = {
            'ACCEPTED': ('TRIP_ACCEPTED', 'Trip accepted', 'Your rider has accepted your trip request.'),
            'ARRIVED': ('RIDER_ARRIVED', 'Rider has arrived', 'Your rider has arrived at the pickup location.'),
            'IN_PROGRESS': ('TRIP_STARTED', 'Trip started', 'Your ZUGU trip has started. You can follow your journey through the app.'),
            'COMPLETED': ('TRIP_COMPLETED', 'Trip completed', 'Your ZUGU trip has been completed successfully.'),
            'EXPIRED': ('TRIP_EXPIRED', 'Trip request expired', 'Your trip request expired without an accepted rider.'),
        }.get(new_status)

        if notification:
            notification_type, title, message = notification
            notify_passenger(
                trip.passenger,
                title=title,
                message=message,
                notification_type=notification_type,
                related_trip=trip,
                data={'trip_id': trip.trip_id},
                deduplication_key=f'trip:{trip.pk}:{new_status.lower()}',
            )
        elif new_status == 'CANCELLED':
            actor = trip.cancelled_by_id or changed_by_id
            if trip.rider and actor == trip.passenger.user_id:
                notify_rider(
                    trip.rider,
                    title='Trip cancelled',
                    message='The passenger cancelled the trip.',
                    notification_type='TRIP_CANCELLED',
                    related_trip=trip,
                    data={'trip_id': trip.trip_id, 'cancelled_by': 'PASSENGER'},
                    deduplication_key=f'trip:{trip.pk}:cancelled:rider',
                )
            else:
                notify_passenger(
                    trip.passenger,
                    title='Trip cancelled',
                    message='Your trip has been cancelled.',
                    notification_type='TRIP_CANCELLED',
                    related_trip=trip,
                    data={'trip_id': trip.trip_id, 'cancelled_by': 'RIDER' if trip.rider else 'ADMIN'},
                    deduplication_key=f'trip:{trip.pk}:cancelled:passenger',
                )
    except Exception:
        logger.exception('Could not create trip status notification (trip_id=%s, status=%s).', trip_id, new_status)


def generate_trip_id():
    count = Trip.objects.count()
    while True:
        count += 1
        trip_id = f"ZUGU-TRIP-{count:06d}"
        if not Trip.objects.filter(trip_id=trip_id).exists():
            return trip_id


@transaction.atomic
def change_status(trip, new_status, user, reason=''):
    previous = trip.status
    allowed = {
        ('REQUESTED', 'ACCEPTED'),
        ('REQUESTED', 'CANCELLED'),
        ('REQUESTED', 'EXPIRED'),
        ('ACCEPTED', 'ARRIVED'),
        ('ACCEPTED', 'CANCELLED'),
        ('ARRIVED', 'IN_PROGRESS'),
        ('ARRIVED', 'CANCELLED'),
        ('IN_PROGRESS', 'COMPLETED'),
        ('IN_PROGRESS', 'CANCELLED'),
    }
    if (previous, new_status) not in allowed:
        raise ValueError(f"Invalid status transition: {previous} to {new_status}.")
    trip.status = new_status
    trip.save(update_fields=['status', 'updated_at'])
    TripStatusHistory.objects.create(
        trip=trip,
        previous_status=previous,
        new_status=new_status,
        changed_by=user,
        reason=reason,
    )
    trip_pk = trip.pk
    user_pk = getattr(user, 'pk', None)
    transaction.on_commit(
        lambda: _notify_status_change(trip_pk, new_status, user_pk)
    )
    return trip


def issue_pin(trip):
    import secrets
    pin = f"{secrets.randbelow(900000) + 100000}"
    trip.pin_hash = make_password(pin)
    trip.pin_attempts = 0
    trip.pin_verified = False
    trip.pin_expires_at = timezone.now() + timedelta(minutes=30)
    trip.save(update_fields=['pin_hash', 'pin_attempts', 'pin_verified', 'pin_expires_at', 'updated_at'])
    return pin


@transaction.atomic
def verify_pin(trip, supplied_pin):
    if trip.pin_verified:
        raise ValueError("This trip verification PIN has already been used.")
    if not trip.pin_expires_at or timezone.now() > trip.pin_expires_at:
        raise ValueError("The trip verification PIN has expired.")
    if trip.pin_attempts >= 5:
        raise ValueError("Too many incorrect PIN attempts.")
    if not check_password(str(supplied_pin), trip.pin_hash):
        trip.pin_attempts += 1
        trip.save(update_fields=['pin_attempts', 'updated_at'])
        raise ValueError("Incorrect trip verification PIN.")
    trip.pin_verified = True
    trip.pin_attempts = 0
    trip.save(update_fields=['pin_verified', 'pin_attempts', 'updated_at'])
    return True


@transaction.atomic
def expire_stale_trip_requests():
    from django.db.models import Q

    cutoff = timezone.now() - timedelta(minutes=5)
    stale = Trip.objects.select_for_update().filter(
        status='REQUESTED',
        rider__isnull=True,
    ).filter(
        Q(scheduled_for__isnull=True, requested_at__lte=cutoff)
        | Q(scheduled_for__isnull=False, scheduled_for__lte=cutoff)
    ).order_by('requested_at')
    expired_count = 0
    for trip in stale:
        change_status(trip, 'EXPIRED', None, 'No rider accepted within the dispatch window.')
        expired_count += 1
    return expired_count
