import logging
import secrets
import string

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from passengers.models import PassengerProfile
from riders.models import Motorcycle, RiderProfile
from trips.models import Trip

from .models import (
    IdentificationLog,
    IdentificationProfile,
    QRReference,
    TripIdentityVerification,
)
from .validators import normalize_reference
from rest_framework.exceptions import ValidationError as DRFValidationError

logger = logging.getLogger(__name__)
User = get_user_model()
ACTIVE_TRIP_STATUSES = ('REQUESTED', 'ACCEPTED', 'ARRIVED', 'IN_PROGRESS')
ELIGIBLE_TRIP_STATUSES = {'ACCEPTED', 'ARRIVED'}


def _notify_user(user, notification_type, title, message, deduplication_key):
    if user is None:
        return

    def dispatch():
        try:
            from notifications.services.notification_service import schedule_notification

            schedule_notification(
                user,
                title=title,
                message=message,
                notification_type=notification_type,
                data={},
                deduplication_key=deduplication_key,
            )
        except Exception:
            logger.exception(
                'Could not schedule identification notification (user_id=%s, type=%s).',
                user.pk,
                notification_type,
            )

    transaction.on_commit(dispatch)


def _new_reference():
    return secrets.token_urlsafe(32)


@transaction.atomic
def ensure_identification(user, identification_type=None, *, notify=False):
    if identification_type is None:
        identification_type = user.role
    if identification_type not in {'RIDER', 'PASSENGER'} or user.role != identification_type:
        raise ValueError('The account role does not match an eligible identification type.')
    if identification_type == 'RIDER':
        profile_exists = RiderProfile.objects.filter(user=user).exists()
    else:
        profile_exists = PassengerProfile.objects.filter(user=user).exists()
    if not profile_exists:
        raise ValueError('An existing rider or passenger profile is required.')

    identification, _ = IdentificationProfile.objects.get_or_create(
        user=user,
        defaults={'identification_type': identification_type},
    )
    if identification.identification_type != identification_type:
        raise ValueError('The existing identification type does not match the account role.')
    current_reference = QRReference.objects.filter(identification=identification, is_active=True).first()
    if current_reference is None:
        for _ in range(3):
            try:
                with transaction.atomic():
                    current_reference = QRReference.objects.create(
                        identification=identification,
                        reference=_new_reference(),
                    )
                break
            except IntegrityError:
                if _ >= 2:
                    current_reference = QRReference.objects.filter(
                        identification=identification,
                        is_active=True,
                    ).first()
                    if current_reference is None:
                        raise
        if notify:
            _notify_user(
                user,
                'IDENTIFICATION_QR_UPDATED',
                'ZUGU QR code ready',
                'Your secure ZUGU identification QR is ready.',
                f'identification:{identification.pk}:qr-created:{current_reference.pk}',
            )
    return identification


def _record_log(*, initiated_by, profile, outcome, method='QR_SCAN', trip=None, metadata=None):
    return IdentificationLog.objects.create(
        initiated_by=initiated_by,
        scanned_identification=profile,
        associated_trip=trip,
        identification_type=profile.identification_type if profile else 'UNKNOWN',
        outcome=outcome,
        verification_method=method,
        metadata=metadata or {},
    )


def _account_state(user, account_status):
    if not user.is_active or account_status == 'DEACTIVATED':
        return 'INACTIVE'
    if account_status in {'SUSPENDED', 'RESTRICTED'}:
        return 'SUSPENDED'
    return None


def evaluate_identification(profile):
    user = profile.user
    if not profile.is_active:
        return {
            'verification_status': 'INACTIVE',
            'outcome': 'INACTIVE',
            'account_status': 'INACTIVE',
            'is_eligible': False,
            'motorcycle': None,
            'motorcycle_verification_status': 'NOT_APPLICABLE',
            'last_verification_at': None,
        }

    if profile.identification_type == 'RIDER':
        rider = RiderProfile.objects.filter(user=user).first()
        if rider is None:
            return _missing_profile_result()
        account_outcome = _account_state(user, rider.account_status)
        if account_outcome is not None or rider.status == 'SUSPENDED':
            return _status_result('SUSPENDED' if account_outcome != 'INACTIVE' else 'INACTIVE')
        latest_verification = rider.verifications.order_by('-verified_at', '-pk').first()
        is_verified = bool(
            user.is_verified
            and rider.status == 'VERIFIED'
            and latest_verification
            and latest_verification.decision == 'APPROVED'
        )
        if is_verified:
            verification_status, outcome = 'VERIFIED', 'VALID_AND_VERIFIED'
        elif rider.status == 'REJECTED' or (latest_verification and latest_verification.decision == 'REJECTED'):
            verification_status, outcome = 'REJECTED', 'VALID_BUT_UNVERIFIED'
        elif rider.status in {'PENDING', 'UNDER_REVIEW'}:
            verification_status, outcome = 'PENDING', 'VALID_BUT_PENDING'
        else:
            verification_status, outcome = 'PENDING', 'VALID_BUT_UNVERIFIED'

        motorcycle = Motorcycle.objects.filter(rider=rider, is_verified=True).order_by(
            '-is_primary', '-created_at', '-pk',
        ).first()
        motorcycle_state = 'VERIFIED' if motorcycle else (
            'UNVERIFIED' if Motorcycle.objects.filter(rider=rider).exists() else 'NOT_REGISTERED'
        )
        active_trip_exists = Trip.objects.filter(rider=rider, status__in=ACTIVE_TRIP_STATUSES).exists()
        return {
            'verification_status': verification_status,
            'outcome': outcome,
            'account_status': rider.account_status,
            'is_eligible': is_verified and motorcycle is not None and not active_trip_exists,
            'motorcycle': motorcycle,
            'motorcycle_verification_status': motorcycle_state,
            'last_verification_at': latest_verification.verified_at if latest_verification else None,
        }

    passenger = PassengerProfile.objects.filter(user=user).first()
    if passenger is None:
        return _missing_profile_result()
    account_outcome = _account_state(user, passenger.account_status)
    if account_outcome is not None:
        return _status_result(account_outcome)
    latest_verification = passenger.verification_history.order_by('-submitted_at', '-pk').first()
    is_verified = bool(
        user.is_verified and latest_verification and latest_verification.status == 'VERIFIED'
    )
    if is_verified:
        verification_status, outcome = 'VERIFIED', 'VALID_AND_VERIFIED'
    elif latest_verification and latest_verification.status == 'REJECTED':
        verification_status, outcome = 'REJECTED', 'VALID_BUT_UNVERIFIED'
    else:
        verification_status, outcome = 'PENDING', 'VALID_BUT_PENDING'
    return {
        'verification_status': verification_status,
        'outcome': outcome,
        'account_status': passenger.account_status,
        'is_eligible': is_verified,
        'motorcycle': None,
        'motorcycle_verification_status': 'NOT_APPLICABLE',
        'last_verification_at': (
            latest_verification.reviewed_at or latest_verification.submitted_at
            if latest_verification else None
        ),
    }


def _missing_profile_result():
    return _status_result('INACTIVE')


def _status_result(state):
    return {
        'verification_status': state,
        'outcome': state,
        'account_status': state,
        'is_eligible': False,
        'motorcycle': None,
        'motorcycle_verification_status': 'NOT_APPLICABLE',
        'last_verification_at': None,
    }


def _safe_display_name(user, identification_type):
    return f'ZUGU {identification_type.title()}'


def _public_identity(profile, state):
    user = profile.user
    motorcycle = state['motorcycle']
    identity = {
        'identification_number': profile.identification_number,
        'identification_type': profile.identification_type,
        'display_name': _safe_display_name(user, profile.identification_type),
        'profile_photo_url': None,
        'verification_status': state['verification_status'],
        'account_status': state['account_status'],
        'is_eligible': state['is_eligible'],
        'identity_match': True,
        'motorcycle_verification_status': state['motorcycle_verification_status'],
        'last_verification_at': state['last_verification_at'],
        'motorcycle': None,
    }
    if motorcycle is not None:
        identity['motorcycle'] = {
            'registration_number': motorcycle.registration_number,
            'make': motorcycle.make,
            'model': motorcycle.model,
            'color': motorcycle.color,
            'verification_status': 'VERIFIED',
        }
    return identity


def resolve_reference(reference, *, initiated_by=None, trip=None, method='QR_SCAN'):
    try:
        normalized = normalize_reference(reference)
    except DRFValidationError:
        _record_log(
            initiated_by=initiated_by,
            profile=None,
            outcome='INVALID_QR',
            method=method,
            trip=trip,
        )
        return None, {'outcome': 'INVALID_QR', 'identity': None}

    qr_reference = QRReference.objects.select_related(
        'identification__user',
    ).filter(reference=normalized).first()
    if qr_reference is None:
        _record_log(
            initiated_by=initiated_by,
            profile=None,
            outcome='NOT_FOUND',
            method=method,
            trip=trip,
        )
        return None, {'outcome': 'NOT_FOUND', 'identity': None}
    profile = qr_reference.identification
    if not qr_reference.is_active:
        _record_log(
            initiated_by=initiated_by,
            profile=profile,
            outcome='REVOKED_QR',
            method=method,
            trip=trip,
        )
        return profile, {'outcome': 'REVOKED_QR', 'identity': None}
    state = evaluate_identification(profile)
    identity = _public_identity(profile, state)
    _record_log(
        initiated_by=initiated_by,
        profile=profile,
        outcome=state['outcome'],
        method=method,
        trip=trip,
    )
    return profile, {'outcome': state['outcome'], 'identity': identity}


@transaction.atomic
def rotate_qr(identification, user, reason='ROTATED'):
    identification = IdentificationProfile.objects.select_for_update().get(pk=identification.pk)
    now = timezone.now()
    QRReference.objects.filter(identification=identification, is_active=True).update(
        is_active=False,
        revoked_at=now,
        revoked_by=user,
        revocation_reason=reason,
    )
    new_reference = QRReference.objects.create(
        identification=identification,
        reference=_new_reference(),
    )
    _record_log(
        initiated_by=user,
        profile=identification,
        outcome='VALID_AND_VERIFIED',
        method='ADMIN' if user.is_staff or user.is_superuser else 'QR_SCAN',
        metadata={'action': 'QR_ROTATED'},
    )
    _notify_user(
        user,
        'IDENTIFICATION_QR_UPDATED',
        'ZUGU QR code regenerated',
        'Your previous QR code was revoked and a new secure code was generated.',
        f'identification:{identification.pk}:qr-rotated:{new_reference.pk}',
    )
    return new_reference


@transaction.atomic
def revoke_qr(identification, actor, reason='REVOKED'):
    identification = IdentificationProfile.objects.select_for_update().get(pk=identification.pk)
    now = timezone.now()
    revoked = QRReference.objects.filter(identification=identification, is_active=True).update(
        is_active=False,
        revoked_at=now,
        revoked_by=actor,
        revocation_reason=reason,
    )
    if revoked:
        _record_log(
            initiated_by=actor,
            profile=identification,
            outcome='REVOKED_QR',
            method='ADMIN' if actor.is_staff or actor.is_superuser else 'QR_SCAN',
            metadata={'action': 'QR_REVOKED'},
        )
        _notify_user(
            identification.user,
            'IDENTIFICATION_QR_UPDATED',
            'ZUGU QR code revoked',
            'Your ZUGU identification QR code has been revoked.',
            f'identification:{identification.pk}:qr-revoked:{now.isoformat()}',
        )
    return revoked


@transaction.atomic
def verify_trip_identity(trip, user, reference, expected_type, session_reference=''):
    if trip.status not in ELIGIBLE_TRIP_STATUSES:
        raise ValueError('Identity checks are available after a rider accepts the trip and before it starts.')
    if expected_type == 'RIDER':
        if trip.passenger.user_id != user.pk or trip.rider_id is None:
            raise PermissionError('Only the passenger on this trip can verify its rider.')
        expected_user = trip.rider.user
    else:
        if trip.rider is None or trip.rider.user_id != user.pk:
            raise PermissionError('Only the assigned rider can verify this trip passenger.')
        expected_user = trip.passenger.user

    scanned_profile, verification = resolve_reference(
        reference,
        initiated_by=user,
        trip=trip,
        method='TRIP_QR',
    )
    identity_matches = bool(scanned_profile and scanned_profile.user_id == expected_user.pk)
    result = verification['outcome']
    if identity_matches:
        if result == 'VALID_AND_VERIFIED':
            result = 'MATCH'
        elif result in {'NOT_FOUND', 'INVALID_QR', 'REVOKED_QR', 'INACTIVE', 'SUSPENDED'}:
            identity_matches = False
        else:
            result = verification['outcome']
    else:
        result = 'MISMATCH' if scanned_profile and verification['identity'] else verification['outcome']
    if result == 'MISMATCH':
        _record_log(
            initiated_by=user,
            profile=scanned_profile,
            outcome='MISMATCH',
            method='TRIP_QR',
            trip=trip,
            metadata={'expected_type': expected_type},
        )

    existing_match = None
    if identity_matches and result == 'MATCH':
        existing_match = TripIdentityVerification.objects.filter(
            trip=trip,
            verified_user=user,
            expected_participant=expected_user,
            verification_result='MATCH',
        ).first()
    if existing_match:
        return existing_match

    try:
        with transaction.atomic():
            record = TripIdentityVerification.objects.create(
                trip=trip,
                verified_user=user,
                scanned_identification=scanned_profile,
                expected_participant=expected_user,
                verification_result=result,
                identity_matches=identity_matches,
                session_reference=session_reference,
                metadata={
                    'verification_status': (
                        verification['identity']['verification_status']
                        if verification['identity']
                        else result
                    ),
                },
            )
    except IntegrityError:
        if result != 'MATCH' or not identity_matches:
            raise
        record = TripIdentityVerification.objects.get(
            trip=trip,
            verified_user=user,
            verification_result='MATCH',
            identity_matches=True,
        )
    if not identity_matches:
        _notify_user(
            user,
            'IDENTITY_MISMATCH',
            'Identity did not match',
            'The scanned identity did not match the expected trip participant. Do not start the trip until resolved.',
            f'trip:{trip.pk}:identity-mismatch:{record.pk}',
        )
        _notify_user(
            expected_user,
            'IDENTITY_MISMATCH',
            'Trip identity check needs attention',
            'An identity check for your trip did not match. Contact support if you believe this is an error.',
            f'trip:{trip.pk}:identity-mismatch:{record.pk}:participant',
        )
    else:
        _notify_user(
            user,
            'IDENTIFICATION_COMPLETED',
            'Trip identity check completed',
            'Your trip identity check has been recorded.',
            f'trip:{trip.pk}:identity-check:{record.pk}:verifier',
        )
        _notify_user(
            expected_user,
            'IDENTIFICATION_COMPLETED',
            'Trip identity check completed',
            'An identity check for your trip has been recorded.',
            f'trip:{trip.pk}:identity-check:{record.pk}:participant',
        )
    return record


def trip_verification_summary(trip):
    return {
        'trip_id': trip.trip_id,
        'trip_status': trip.status,
        'trip_pin_verified': trip.pin_verified,
        'passenger_confirmation': _latest_confirmation(
            trip,
            trip.passenger.user,
            trip.rider.user if trip.rider else None,
        ),
        'rider_confirmation': _latest_confirmation(
            trip,
            trip.rider.user if trip.rider else None,
            trip.passenger.user,
        ),
        'trip_started': trip.status == 'IN_PROGRESS',
    }


def _latest_confirmation(trip, verifier, expected):
    if verifier is None or expected is None:
        return {'confirmed': False, 'result': 'NOT_AVAILABLE', 'verified_at': None}
    confirmations = TripIdentityVerification.objects.filter(
        trip=trip,
        verified_user=verifier,
        expected_participant=expected,
    )
    record = confirmations.filter(
        verification_result='MATCH',
        identity_matches=True,
    ).order_by('-timestamp').first() or confirmations.order_by('-timestamp').first()
    if record is None:
        return {'confirmed': False, 'result': 'NOT_CHECKED', 'verified_at': None}
    return {
        'confirmed': record.identity_matches and record.verification_result == 'MATCH',
        'result': record.verification_result,
        'verified_at': record.timestamp,
    }


@transaction.atomic
def set_identification_active(identification, actor, active):
    identification = IdentificationProfile.objects.select_for_update().get(pk=identification.pk)
    identification.is_active = active
    identification.save(update_fields=['is_active', 'updated_at'])
    if not active:
        revoke_qr(identification, actor, reason='ADMIN_REVOKED')
        outcome = 'INACTIVE'
        action = 'IDENTIFICATION_DEACTIVATED'
    else:
        if not QRReference.objects.filter(identification=identification, is_active=True).exists():
            QRReference.objects.create(identification=identification, reference=_new_reference())
        outcome = 'VALID_AND_VERIFIED'
        action = 'IDENTIFICATION_ACTIVATED'
    _record_log(
        initiated_by=actor,
        profile=identification,
        outcome=outcome,
        method='ADMIN',
        metadata={'action': action},
    )
    if active:
        _notify_user(
            identification.user,
            'IDENTIFICATION_QR_UPDATED',
            'ZUGU identification reactivated',
            'Your ZUGU identification is active again.',
            f'identification:{identification.pk}:activated:{identification.updated_at.isoformat()}',
        )
    return identification
