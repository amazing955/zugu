import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction

from notifications.models import (
    DeviceToken,
    Notification,
    NotificationDelivery,
    NotificationPreference,
)
from notifications.services.delivery_service import broadcast_notification

logger = logging.getLogger(__name__)

TRIP_TYPES = {
    'TRIP_REQUEST', 'TRIP_ACCEPTED', 'RIDER_ARRIVED',
    'TRIP_STARTED', 'TRIP_COMPLETED', 'TRIP_CANCELLED',
    'TRIP_UPDATED', 'TRIP_EXPIRED',
}
SAFETY_TYPES = {'EMERGENCY_ALERT', 'INCIDENT_REPORTED', 'SAFETY_ALERT'}
VERIFICATION_TYPES = {'VERIFICATION_APPROVED', 'VERIFICATION_REJECTED'}
MANDATORY_DELIVERY_TYPES = SAFETY_TYPES


def _category_enabled(preferences, notification_type):
    if notification_type in MANDATORY_DELIVERY_TYPES:
        return True
    if notification_type in TRIP_TYPES:
        return preferences.trip_updates_enabled
    if notification_type in VERIFICATION_TYPES or notification_type.startswith('ACCOUNT_'):
        return preferences.verification_updates_enabled
    return True


def _dispatch_push(notification):
    preferences, _ = NotificationPreference.objects.get_or_create(user=notification.recipient)
    mandatory = (
        notification.priority == 'CRITICAL'
        or notification.notification_type in MANDATORY_DELIVERY_TYPES
    )
    if not preferences.push_enabled and not mandatory:
        NotificationDelivery.objects.update_or_create(
            notification=notification,
            channel='PUSH',
            defaults={
                'status': 'SKIPPED',
                'attempts': 0,
                'error_message': 'Push disabled by user preference.',
            },
        )
        return
    if not getattr(settings, 'FIREBASE_ENABLED', False):
        logger.info('Push delivery skipped because Firebase is not configured (notification_id=%s).', notification.pk)
        NotificationDelivery.objects.update_or_create(
            notification=notification,
            channel='PUSH',
            defaults={
                'status': 'SKIPPED',
                'attempts': 0,
                'error_message': 'Firebase is not configured.',
            },
        )
        return
    try:
        NotificationDelivery.objects.update_or_create(
            notification=notification,
            channel='PUSH',
            defaults={
                'status': 'PENDING',
                'error_message': '',
            },
        )
        from notifications.services.tasks import deliver_push_notification
        deliver_push_notification.delay(notification.pk)
    except Exception as exc:
        NotificationDelivery.objects.update_or_create(
            notification=notification,
            channel='PUSH',
            defaults={
                'status': 'FAILED',
                'error_message': type(exc).__name__,
            },
        )
        logger.warning(
            'Could not enqueue push notification (notification_id=%s, error=%s).',
            notification.pk,
            type(exc).__name__,
        )


def create_notification(
    recipient,
    title,
    message,
    notification_type='GENERAL',
    priority='NORMAL',
    related_trip=None,
    data=None,
    deduplication_key=None,
):
    preferences, _ = NotificationPreference.objects.get_or_create(user=recipient)
    category_enabled = _category_enabled(preferences, notification_type)
    mandatory = priority == 'CRITICAL' or notification_type in MANDATORY_DELIVERY_TYPES
    if not category_enabled and not mandatory:
        return None

    try:
        with transaction.atomic():
            notification, created = Notification.objects.get_or_create(
                deduplication_key=deduplication_key,
                defaults={
                    'recipient': recipient,
                    'title': title,
                    'message': message,
                    'notification_type': notification_type,
                    'priority': priority,
                    'related_trip': related_trip,
                    'data': data or {},
                },
            ) if deduplication_key else (
                Notification.objects.create(
                    recipient=recipient,
                    title=title,
                    message=message,
                    notification_type=notification_type,
                    priority=priority,
                    related_trip=related_trip,
                    data=data or {},
                ),
                True,
            )
            if not created:
                return notification

            if preferences.in_app_enabled or mandatory:
                NotificationDelivery.objects.create(
                    notification=notification,
                    channel='IN_APP',
                    status='SENT',
                    attempts=1,
                )
                transaction.on_commit(lambda: _safe_broadcast(notification.pk))
            transaction.on_commit(lambda: _safe_push_dispatch(notification.pk))
            return notification
    except IntegrityError:
        if deduplication_key:
            return Notification.objects.filter(deduplication_key=deduplication_key).first()
        raise


def _safe_broadcast(notification_id):
    notification = Notification.objects.filter(pk=notification_id).first()
    if notification:
        broadcast_notification(notification)


def _safe_push_dispatch(notification_id):
    notification = Notification.objects.filter(pk=notification_id).first()
    if notification:
        try:
            _dispatch_push(notification)
        except Exception:
            logger.exception('Push dispatch failed (notification_id=%s).', notification_id)


def notify_user(user, **kwargs):
    return create_notification(recipient=user, **kwargs)


def schedule_notification(user, **kwargs):
    def dispatch():
        try:
            create_notification(recipient=user, **kwargs)
        except Exception:
            logger.exception(
                'Notification creation failed after source transaction committed (user_id=%s, type=%s).',
                user.pk,
                kwargs.get('notification_type', 'GENERAL'),
            )

    transaction.on_commit(dispatch)


def notify_passenger(passenger, **kwargs):
    return notify_user(passenger.user, **kwargs)


def notify_rider(rider, **kwargs):
    return notify_user(rider.user, **kwargs)


def notify_eligible_riders(trip):
    from django.utils import timezone
    from riders.models import RiderProfile
    from trips.services.fare_service import haversine_km

    radius_km = float(getattr(settings, 'ZUGU_DISPATCH_RADIUS_KM', 15))
    rider_profiles = RiderProfile.objects.filter(
        status='VERIFIED',
        account_status='ACTIVE',
        is_online=True,
        last_latitude__isnull=False,
        last_longitude__isnull=False,
        last_location_at__gte=timezone.now() - timedelta(minutes=3),
        user__role='RIDER',
        motorcycles__is_verified=True,
    ).exclude(
        trips__status__in={'REQUESTED', 'ACCEPTED', 'ARRIVED', 'IN_PROGRESS'}
    ).select_related('user').distinct()

    for rider in rider_profiles.iterator():
        distance = haversine_km(
            rider.last_latitude, rider.last_longitude,
            trip.pickup_latitude, trip.pickup_longitude,
        )
        if distance > radius_km:
            continue
        recipient = rider.user
        create_notification(
            recipient=recipient,
            title='Trip request nearby',
            message=f'A passenger needs a ride about {distance:.1f} km from your current location.',
            notification_type='TRIP_REQUEST',
            priority='NORMAL',
            related_trip=trip,
            data={'trip_id': trip.trip_id, 'pickup_distance_km': str(distance)},
            deduplication_key=f'trip-request:{trip.pk}:rider:{recipient.pk}',
        )


def mark_notification_as_read(notification):
    from django.utils import timezone

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=['is_read', 'read_at', 'updated_at'])
    return notification
