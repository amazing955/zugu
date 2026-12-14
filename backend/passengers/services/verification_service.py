from django.db import transaction
from django.utils import timezone

from passengers.models import PassengerVerification


@transaction.atomic
def approve_passenger(passenger, administrator, comments=''):
    approved_documents = passenger.documents.filter(status='APPROVED').count()
    if approved_documents < 1:
        raise ValueError("At least one approved verification document is required.")
    record = PassengerVerification.objects.create(
        passenger=passenger,
        status='VERIFIED',
        reviewed_at=timezone.now(),
        reviewed_by=administrator,
        review_comments=comments,
    )
    passenger.user.is_verified = True
    passenger.user.save(update_fields=['is_verified'])
    from notifications.services.notification_service import schedule_notification
    schedule_notification(
        passenger.user,
        title='Passenger verification approved',
        message='Your passenger verification is approved. You can continue using ZUGU services.',
        notification_type='VERIFICATION_APPROVED',
        data={},
        deduplication_key=f'passenger-verification:{passenger.pk}:approved:{record.pk}',
    )
    return record


@transaction.atomic
def reject_passenger(passenger, administrator, reason):
    if not reason:
        raise ValueError("A rejection reason is required.")
    record = PassengerVerification.objects.create(
        passenger=passenger,
        status='REJECTED',
        reviewed_at=timezone.now(),
        reviewed_by=administrator,
        rejection_reason=reason,
    )
    passenger.user.is_verified = False
    passenger.user.save(update_fields=['is_verified'])
    from notifications.services.notification_service import schedule_notification
    schedule_notification(
        passenger.user,
        title='Passenger verification needs attention',
        message='Your passenger verification was not approved. Review the status in the app and submit updated information.',
        notification_type='VERIFICATION_REJECTED',
        data={},
        deduplication_key=f'passenger-verification:{passenger.pk}:rejected:{record.pk}',
    )
    return record
