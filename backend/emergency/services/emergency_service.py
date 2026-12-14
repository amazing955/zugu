import hashlib
import logging
import re
from datetime import timedelta
from decimal import Decimal

from asgiref.sync import async_to_sync
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.module_loading import import_string

from passengers.models import PassengerEmergencyContact
from riders.models import EmergencyContact as RiderEmergencyContact
from trips.models import Trip, TripLocation

from emergency.models import (
    EmergencyActivity,
    EmergencyAlert,
    EmergencyContactNotification,
    EmergencyLocationUpdate,
)
from .sms import SMSProviderUnavailable, UnconfiguredSMSProvider

logger = logging.getLogger(__name__)
User = get_user_model()
ACTIVE_TRIP_STATUSES = ('ACCEPTED', 'ARRIVED', 'IN_PROGRESS')
ACTIVE_EMERGENCY_STATUSES = ('ACTIVE', 'ACKNOWLEDGED', 'RESPONDING')
LOCATION_INTERVAL_SECONDS = 3
MAX_LOCATION_AGE = timedelta(minutes=5)
SUBMISSION_DEDUPE_WINDOW = timedelta(seconds=30)


def _activity(emergency, action, actor, description='', *, previous_status='', new_status='', metadata=None):
    return EmergencyActivity.objects.create(
        emergency=emergency,
        actor=actor,
        action=action,
        description=description,
        previous_status=previous_status,
        new_status=new_status,
        metadata=metadata or {},
    )


def _validate_timestamp(recorded_at, *, allow_stale=False):
    now = timezone.now()
    if not timezone.is_aware(recorded_at):
        raise ValidationError({'recorded_at': 'Timestamp must include a timezone.'})
    if recorded_at > now + timedelta(seconds=30):
        raise ValidationError({'recorded_at': 'Timestamp cannot be in the future.'})
    if not allow_stale and now - recorded_at > MAX_LOCATION_AGE:
        raise ValidationError({'recorded_at': 'Location timestamp is too old.'})


def _latest_trip_location(user, trip=None):
    if trip is not None:
        return trip.locations.order_by('-recorded_at', '-pk').first()
    if user.role == 'RIDER':
        trips = Trip.objects.filter(rider__user=user, status__in=ACTIVE_TRIP_STATUSES)
    elif user.role == 'PASSENGER':
        trips = Trip.objects.filter(passenger__user=user, status__in=ACTIVE_TRIP_STATUSES)
    else:
        return None
    return TripLocation.objects.filter(trip__in=trips).order_by('-recorded_at', '-pk').first()


def _contact_snapshots(user):
    if user.role == 'RIDER':
        contacts = RiderEmergencyContact.objects.filter(rider__user=user).order_by('pk')
        return [
            {
                'id': contact.pk,
                'kind': 'rider',
                'name': contact.name,
                'relationship': contact.relationship,
                'phone': contact.phone_number,
            }
            for contact in contacts
        ]
    if user.role == 'PASSENGER':
        contacts = PassengerEmergencyContact.objects.filter(passenger__user=user).order_by('pk')
        return [
            {
                'id': contact.pk,
                'kind': 'passenger',
                'name': contact.full_name,
                'relationship': contact.relationship,
                'phone': contact.phone_number,
            }
            for contact in contacts
        ]
    return []


def _normalized_phone(value):
    if not value:
        return ''
    return re.sub(r'[\s().-]', '', value.strip())


def _contact_key(contact, normalized_phone):
    raw_key = normalized_phone or (
        f"{contact['kind']}:{contact['id']}:{contact['name']}:{contact['relationship']}"
    )
    return hashlib.sha256(raw_key.casefold().encode('utf-8')).hexdigest()


def trigger_emergency(user, values, idempotency_key=None):
    if user.role not in {'RIDER', 'PASSENGER'}:
        raise ValidationError('Only riders and passengers can trigger an emergency alert.')
    if idempotency_key is not None:
        idempotency_key = idempotency_key.strip()
        if not idempotency_key or len(idempotency_key) > 100:
            raise ValidationError({'Idempotency-Key': 'Provide a key of 1 to 100 characters.'})

    try:
        with transaction.atomic():
            User.objects.select_for_update().get(pk=user.pk)
            if idempotency_key:
                existing = EmergencyAlert.objects.filter(
                    reporter=user,
                    idempotency_key=idempotency_key,
                ).first()
                if existing:
                    return existing, False

            trip = None
            supplied_trip_id = values.get('trip_id')
            if supplied_trip_id:
                trip = Trip.objects.select_related('passenger__user', 'rider__user').filter(
                    trip_id=supplied_trip_id
                ).first()
                if trip is None:
                    raise ValidationError({'trip_id': 'The trip does not exist.'})
                is_participant = (
                    trip.passenger.user_id == user.pk
                    or (trip.rider_id and trip.rider.user_id == user.pk)
                )
                if not is_participant:
                    raise ValidationError({'trip_id': 'You are not a participant in this trip.'})
                if trip.status not in ACTIVE_TRIP_STATUSES:
                    raise ValidationError({'trip_id': 'The trip is not active.'})

            latitude = values.get('latitude')
            longitude = values.get('longitude')
            accuracy = values.get('location_accuracy')
            recorded_at = values.get('recorded_at')
            source = 'GPS'
            if latitude is not None:
                recorded_at = recorded_at or timezone.now()
                _validate_timestamp(recorded_at)
            else:
                latest = _latest_trip_location(user, trip)
                if latest is not None:
                    latitude = latest.latitude
                    longitude = latest.longitude
                    accuracy = latest.accuracy
                    recorded_at = latest.recorded_at
                    source = 'LAST_KNOWN'

            if not idempotency_key:
                duplicate = EmergencyAlert.objects.filter(
                    reporter=user,
                    trip=trip,
                    category=values.get('category', 'OTHER'),
                    description='' if values.get('cannot_safely_provide_details') else values.get('description', ''),
                    cannot_safely_provide_details=values.get('cannot_safely_provide_details', False),
                    latitude=latitude,
                    longitude=longitude,
                    status__in=ACTIVE_EMERGENCY_STATUSES,
                    triggered_at__gte=timezone.now() - SUBMISSION_DEDUPE_WINDOW,
                ).first()
                if duplicate:
                    return duplicate, False

            emergency = EmergencyAlert.objects.create(
                reporter=user,
                trip=trip,
                category=values.get('category', 'OTHER'),
                description='' if values.get('cannot_safely_provide_details') else values.get('description', ''),
                cannot_safely_provide_details=values.get('cannot_safely_provide_details', False),
                latitude=latitude,
                longitude=longitude,
                location_accuracy=accuracy,
                last_known_location_at=recorded_at,
                priority='CRITICAL',
                idempotency_key=idempotency_key,
            )
            if latitude is not None:
                EmergencyLocationUpdate.objects.create(
                    emergency=emergency,
                    latitude=latitude,
                    longitude=longitude,
                    accuracy=accuracy,
                    recorded_at=recorded_at,
                    source=source,
                )
            _activity(
                emergency,
                'TRIGGERED',
                user,
                'Emergency alert triggered.',
                new_status='ACTIVE',
                metadata={'location_source': source if latitude is not None else 'NONE'},
            )
            _queue_contact_attempts(emergency, _contact_snapshots(user))
            transaction.on_commit(lambda emergency_id=emergency.pk: _dispatch_trigger_notifications(emergency_id))
            return emergency, True
    except IntegrityError:
        if idempotency_key:
            existing = EmergencyAlert.objects.filter(
                reporter=user,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                return existing, False
        raise


def _queue_contact_attempts(emergency, contacts):
    seen = set()
    for contact in contacts:
        phone = _normalized_phone(contact['phone'])
        dedupe = _contact_key(contact, phone)
        if dedupe in seen:
            continue
        seen.add(dedupe)
        valid_phone = bool(re.fullmatch(r'\+?[0-9]{7,15}', phone))
        EmergencyContactNotification.objects.create(
            emergency=emergency,
            contact_key=dedupe,
            contact_name=contact['name'][:150],
            contact_phone_number=phone[:32],
            contact_relationship=contact['relationship'][:100],
            notification_channel='SMS' if valid_phone else 'OTHER',
            delivery_status='PENDING',
        )


def _sms_provider():
    provider_path = getattr(settings, 'EMERGENCY_SMS_PROVIDER', None)
    if not provider_path:
        return UnconfiguredSMSProvider()
    try:
        provider_class = import_string(provider_path)
        return provider_class()
    except (ImportError, AttributeError, TypeError):
        logger.exception('Could not load configured emergency SMS provider.')
        raise SMSProviderUnavailable('The configured emergency SMS provider is invalid.')


def _dispatch_contact_attempt(attempt_id):
    attempt = EmergencyContactNotification.objects.select_related('emergency').filter(pk=attempt_id).first()
    if attempt is None or attempt.delivery_status != 'PENDING':
        return
    if attempt.notification_channel != 'SMS':
        attempt.delivery_status = 'FAILED'
        attempt.error_message = 'No valid phone number is available for this contact.'
        attempt.save(update_fields=['delivery_status', 'error_message'])
        return
    try:
        provider = _sms_provider()
        response = provider.send(
            attempt.contact_phone_number,
            (
                f"ZUGU emergency {attempt.emergency.emergency_reference}: "
                f"{attempt.emergency.category}. View: /api/emergency/{attempt.emergency_id}/"
            ),
        )
        if not isinstance(response, dict) or not response.get('success'):
            raise SMSProviderUnavailable('The SMS provider did not confirm delivery.')
        attempt.delivery_status = 'SENT'
        attempt.provider_reference = str(response.get('provider_reference', ''))[:255]
        attempt.delivered_at = timezone.now()
        attempt.error_message = ''
    except SMSProviderUnavailable as exc:
        attempt.delivery_status = 'FAILED'
        attempt.error_message = str(exc)[:500] or type(exc).__name__
        logger.warning(
            'Emergency contact SMS unavailable (emergency_id=%s, attempt_id=%s, error=%s).',
            attempt.emergency_id,
            attempt.pk,
            type(exc).__name__,
        )
    except Exception as exc:
        attempt.delivery_status = 'FAILED'
        attempt.error_message = type(exc).__name__
        logger.exception(
            'Emergency contact SMS delivery failed (emergency_id=%s, attempt_id=%s).',
            attempt.emergency_id,
            attempt.pk,
        )
    attempt.save(update_fields=[
        'delivery_status', 'provider_reference', 'delivered_at', 'error_message',
    ])


def _dispatch_trigger_notifications(emergency_id):
    emergency = EmergencyAlert.objects.select_related(
        'reporter', 'trip__passenger__user', 'trip__rider__user',
    ).filter(pk=emergency_id).first()
    if emergency is None:
        return
    recipients = set(
        User.objects.filter(is_active=True).filter(Q(is_staff=True) | Q(is_superuser=True))
        .values_list('pk', flat=True)
    )
    if emergency.trip_id:
        trip = emergency.trip
        other_user_id = (
            trip.rider.user_id if trip.passenger.user_id == emergency.reporter_id
            and trip.rider_id else
            trip.passenger.user_id if trip.rider_id and trip.rider.user_id == emergency.reporter_id
            else None
        )
        if other_user_id and other_user_id != emergency.reporter_id:
            recipients.add(other_user_id)

    data = {
        'emergency_reference': emergency.emergency_reference,
        'emergency_id': emergency.pk,
        'category': emergency.category,
        'latitude': float(emergency.latitude) if emergency.latitude is not None else None,
        'longitude': float(emergency.longitude) if emergency.longitude is not None else None,
        'location_recorded_at': (
            emergency.last_known_location_at.isoformat()
            if emergency.last_known_location_at else None
        ),
        'silent': emergency.cannot_safely_provide_details,
        'url': f'/api/emergency/{emergency.pk}/',
    }
    for recipient in User.objects.filter(pk__in=recipients, is_active=True):
        try:
            from notifications.services.notification_service import schedule_notification

            schedule_notification(
                recipient,
                title='Emergency alert',
                message=(
                    f'Emergency {emergency.emergency_reference}: '
                    f'{emergency.category.replace("_", " ").lower()}.'
                ),
                notification_type='EMERGENCY_ALERT',
                priority='CRITICAL',
                related_trip=emergency.trip,
                data=data,
                deduplication_key=f'emergency:{emergency.pk}:recipient:{recipient.pk}',
            )
        except Exception:
            logger.exception(
                'Could not schedule emergency alert notification (emergency_id=%s, user_id=%s).',
                emergency.pk,
                recipient.pk,
            )
    for attempt_id in emergency.contact_notifications.values_list('pk', flat=True):
        _dispatch_contact_attempt(attempt_id)


def record_emergency_location(emergency, user, values):
    latitude = values['latitude']
    longitude = values['longitude']
    accuracy = values.get('accuracy')
    recorded_at = values.get('recorded_at') or timezone.now()
    _validate_timestamp(recorded_at)
    with transaction.atomic():
        locked = EmergencyAlert.objects.select_for_update().get(pk=emergency.pk)
        if locked.reporter_id != user.pk:
            raise PermissionError('Only the reporter can submit emergency locations.')
        if locked.status not in ACTIVE_EMERGENCY_STATUSES:
            raise ValidationError('Location updates are closed for this emergency.')
        latest = locked.locations.order_by('-created_at', '-pk').first()
        if latest and timezone.now() - latest.created_at < timedelta(seconds=LOCATION_INTERVAL_SECONDS):
            raise ValidationError('Emergency location updates are too frequent.')
        if latest and recorded_at <= latest.recorded_at:
            raise ValidationError({'recorded_at': 'Timestamp must be newer than the previous location.'})
        update = EmergencyLocationUpdate.objects.create(
            emergency=locked,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            recorded_at=recorded_at,
            source='GPS',
        )
        locked.latitude = latitude
        locked.longitude = longitude
        locked.location_accuracy = accuracy
        locked.last_known_location_at = recorded_at
        locked.save(update_fields=[
            'latitude', 'longitude', 'location_accuracy',
            'last_known_location_at', 'updated_at',
        ])
        _activity(locked, 'LOCATION_UPDATED', user, 'Emergency location updated.')
        transaction.on_commit(lambda update_id=update.pk: _broadcast_location_update(update_id))
        return update


def _broadcast_location_update(update_id):
    update = EmergencyLocationUpdate.objects.select_related('emergency').filter(pk=update_id).first()
    if update is None:
        return
    try:
        from channels.layers import get_channel_layer

        channel_layer = get_channel_layer()
        if channel_layer is None:
            raise RuntimeError('No Channels layer is configured.')
        async_to_sync(channel_layer.group_send)(
            f'emergency_tracking_{update.emergency_id}',
            {
                'type': 'emergency.location',
                'payload': {
                    'type': 'emergency_location',
                    'emergency_id': update.emergency_id,
                    'emergency_reference': update.emergency.emergency_reference,
                    'latitude': float(update.latitude),
                    'longitude': float(update.longitude),
                    'accuracy': float(update.accuracy) if update.accuracy is not None else None,
                    'recorded_at': update.recorded_at.isoformat(),
                    'source': update.source,
                },
            },
        )
    except Exception:
        logger.exception(
            'Could not broadcast emergency location (emergency_id=%s, location_id=%s).',
            update.emergency_id,
            update.pk,
        )


def can_access_emergency(user, emergency):
    if not user or not user.is_authenticated:
        return False
    if user.is_staff or user.is_superuser or emergency.reporter_id == user.pk:
        return True
    if not emergency.trip_id:
        return False
    return (
        emergency.trip.passenger.user_id == user.pk
        or bool(emergency.trip.rider_id and emergency.trip.rider.user_id == user.pk)
    )


def transition_emergency(emergency, actor, action, *, notes='', reason=''):
    with transaction.atomic():
        locked = EmergencyAlert.objects.select_for_update().select_related(
            'reporter', 'trip__passenger__user', 'trip__rider__user',
        ).get(pk=emergency.pk)
        is_admin = actor.is_staff or actor.is_superuser
        previous_status = locked.status
        if action == 'ACKNOWLEDGED':
            allowed = is_admin and previous_status == 'ACTIVE'
        elif action == 'RESPONDING':
            allowed = is_admin and previous_status == 'ACKNOWLEDGED'
        elif action == 'RESOLVED':
            allowed = is_admin and previous_status in {'ACTIVE', 'RESPONDING'} and bool(notes.strip())
            if not notes.strip() and is_admin:
                raise ValidationError({'notes': 'Resolution notes are required.'})
        elif action == 'FALSE_ALARM':
            allowed = is_admin and previous_status in {'ACTIVE', 'ACKNOWLEDGED'} and bool(reason.strip())
            if not reason.strip() and is_admin:
                raise ValidationError({'reason': 'A false alarm reason is required.'})
        elif action == 'CANCELLED':
            allowed = (
                (locked.reporter_id == actor.pk and previous_status == 'ACTIVE')
                or (is_admin and previous_status == 'ACKNOWLEDGED')
            )
        else:
            raise ValidationError('Unsupported emergency action.')
        if not allowed:
            raise PermissionError('You are not authorized to perform this emergency action.')

        locked.status = action
        update_fields = ['status', 'updated_at']
        if action == 'ACKNOWLEDGED':
            locked.acknowledged_at = timezone.now()
            update_fields.append('acknowledged_at')
        elif action == 'RESOLVED':
            locked.resolved_at = timezone.now()
            locked.resolution_notes = notes.strip()
            update_fields.extend(['resolved_at', 'resolution_notes'])
        elif action == 'FALSE_ALARM':
            locked.false_alarm_reason = reason.strip()
            update_fields.append('false_alarm_reason')
        locked.save(update_fields=update_fields)
        _activity(
            locked,
            action,
            actor,
            notes.strip() if action == 'RESOLVED' else reason.strip() if action == 'FALSE_ALARM' else '',
            previous_status=previous_status,
            new_status=action,
        )
        return locked


def assign_emergency(emergency, actor, assignee):
    if not assignee.is_active or not (assignee.is_staff or assignee.is_superuser):
        raise ValidationError({'assigned_admin_id': 'The assignee must be an active administrator.'})
    with transaction.atomic():
        locked = EmergencyAlert.objects.select_for_update().get(pk=emergency.pk)
        if locked.status not in ACTIVE_EMERGENCY_STATUSES:
            raise ValidationError('A closed emergency cannot be assigned.')
        locked.assigned_admin = assignee
        locked.save(update_fields=['assigned_admin', 'updated_at'])
        _activity(
            locked,
            'ASSIGNED',
            actor,
            'Emergency assigned to an administrator.',
            metadata={'assigned_admin_id': assignee.pk},
        )
        return locked
