from django.db import transaction
from django.utils import timezone

from .models import RiderProfile, Verification


def generate_zugu_id(rider):
    if rider.zugu_id:
        return rider.zugu_id
    last = RiderProfile.objects.exclude(zugu_id__isnull=True).exclude(zugu_id='').count()
    candidate = f"ZUGU-RD-{last + 1:06d}"
    while RiderProfile.objects.filter(zugu_id=candidate).exists():
        last += 1
        candidate = f"ZUGU-RD-{last + 1:06d}"
    rider.zugu_id = candidate
    rider.save(update_fields=['zugu_id', 'updated_at'])
    return candidate


@transaction.atomic
def submit_for_verification(rider):
    required_document_types = {'NATIONAL_ID', 'DRIVING_PERMIT', 'MOTORCYCLE_LOGBOOK'}
    submitted_types = set(rider.documents.values_list('document_type', flat=True))
    if not required_document_types.issubset(submitted_types):
        raise ValueError("National ID, driving permit and motorcycle logbook documents are required.")
    if not rider.motorcycles.exists():
        raise ValueError("At least one motorcycle is required.")
    if not rider.address or not rider.district or not rider.date_of_birth:
        raise ValueError("Address, district and date of birth are required.")

    rider.status = 'UNDER_REVIEW'
    rider.submitted_for_review_at = timezone.now()
    rider.save(update_fields=['status', 'submitted_for_review_at', 'updated_at'])
    Verification.objects.create(rider=rider, decision='SUBMITTED', comments='Submitted for administrator review.')
    return rider


@transaction.atomic
def approve_rider(rider, administrator):
    required_document_types = {'NATIONAL_ID', 'DRIVING_PERMIT', 'MOTORCYCLE_LOGBOOK'}
    submitted_types = set(
        rider.documents.filter(status='APPROVED').values_list('document_type', flat=True)
    )
    if not required_document_types.issubset(submitted_types):
        raise ValueError("All mandatory documents must be approved before rider approval.")
    if not rider.address or not rider.district or not rider.date_of_birth:
        raise ValueError("Mandatory rider profile information is incomplete.")
    if not rider.motorcycles.exists():
        raise ValueError("At least one motorcycle must be registered before approval.")

    generate_zugu_id(rider)
    rider.status = 'VERIFIED'
    rider.account_status = 'ACTIVE'
    rider.is_online = False
    rider.save(update_fields=['status', 'account_status', 'is_online', 'zugu_id', 'updated_at'])
    # Approval of the rider's submitted vehicle is the administrator's vehicle verification.
    rider.motorcycles.update(is_verified=True)
    rider.user.is_verified = True
    rider.user.save(update_fields=['is_verified'])
    verification = Verification.objects.create(
        rider=rider,
        verified_by=administrator,
        decision='APPROVED',
        comments='Rider profile and registered motorcycle approved.'
    )
    from notifications.services.notification_service import schedule_notification
    schedule_notification(
        rider.user,
        title='Rider verification approved',
        message='Your rider verification is approved. You can now go online and receive eligible trip requests.',
        notification_type='VERIFICATION_APPROVED',
        data={},
        deduplication_key=f'rider-verification:{rider.pk}:approved:{verification.pk}',
    )
    return rider


@transaction.atomic
def reject_rider(rider, administrator, reason):
    if not reason:
        raise ValueError("A rejection reason is required.")
    rider.status = 'REJECTED'
    rider.is_online = False
    rider.save(update_fields=['status', 'is_online', 'updated_at'])
    rider.user.is_verified = False
    rider.user.save(update_fields=['is_verified'])
    Verification.objects.create(
        rider=rider,
        verified_by=administrator,
        decision='REJECTED',
        comments=reason
    )
    from notifications.services.notification_service import schedule_notification
    schedule_notification(
        rider.user,
        title='Rider verification needs attention',
        message='Your rider verification was not approved. Review the status in the app and update your submission.',
        notification_type='VERIFICATION_REJECTED',
        data={},
        deduplication_key=f'rider-verification:{rider.pk}:rejected:{rider.verifications.count()}',
    )
    return rider
