import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from passengers.models import PassengerProfile
from riders.models import RiderProfile
from trips.models import Trip

from .models import (
    Incident,
    IncidentActivity,
    IncidentEvidence,
    IncidentInformationRequest,
    IncidentStatusHistory,
)

User = get_user_model()
logger = logging.getLogger(__name__)

STATUS_TRANSITIONS = {
    'SUBMITTED': {'UNDER_REVIEW', 'AWAITING_INFORMATION', 'REJECTED'},
    'UNDER_REVIEW': {'INVESTIGATING', 'AWAITING_INFORMATION', 'RESOLVED', 'REJECTED'},
    'INVESTIGATING': {'AWAITING_INFORMATION', 'RESOLVED', 'REJECTED'},
    'AWAITING_INFORMATION': {'INVESTIGATING', 'RESOLVED', 'REJECTED'},
    'RESOLVED': {'CLOSED'},
}


def _activity(incident, activity_type, actor, summary, *, internal=False):
    return IncidentActivity.objects.create(
        incident=incident,
        activity_type=activity_type,
        actor=actor,
        summary=summary,
        is_internal=internal,
    )


def _notify(user, *, notification_type, title, message, deduplication_key, incident):
    if user is None:
        return
    from notifications.services.notification_service import schedule_notification

    schedule_notification(
        user,
        title=title,
        message=message,
        notification_type=notification_type,
        data={'incident_reference': incident.incident_reference},
        deduplication_key=deduplication_key,
    )


def _notify_admins(incident):
    try:
        for administrator in User.objects.filter(is_active=True).filter(
            Q(is_staff=True) | Q(is_superuser=True)
        ).iterator():
            _notify(
                administrator,
                notification_type='INCIDENT_REPORTED',
                title='New incident report',
                message='A new incident report requires review.',
                deduplication_key=f'incident:{incident.pk}:reported:admin:{administrator.pk}',
                incident=incident,
            )
    except Exception:
        logger.exception('Could not schedule incident review notifications (incident_id=%s).', incident.pk)


def _notify_relevant_admins(incident, *, notification_type, title, message, deduplication_key):
    administrators = (
        [incident.assigned_admin]
        if incident.assigned_admin_id
        else User.objects.filter(is_active=True).filter(Q(is_staff=True) | Q(is_superuser=True))
    )
    try:
        for administrator in administrators:
            _notify(
                administrator,
                notification_type=notification_type,
                title=title,
                message=message,
                deduplication_key=f'{deduplication_key}:admin:{administrator.pk}',
                incident=incident,
            )
    except Exception:
        logger.exception('Could not schedule incident administrator notification (incident_id=%s).', incident.pk)


@transaction.atomic
def submit_incident(user, values):
    reporter_role = user.role
    if reporter_role == 'PASSENGER':
        reporter = PassengerProfile.objects.filter(user=user).first()
        if reporter is None:
            raise ValidationError('A passenger profile is required to report an incident.')
        reported_rider = RiderProfile.objects.filter(pk=values.get('reported_rider_id')).first()
        if reported_rider is None:
            raise ValidationError({'reported_rider_id': 'Select an existing rider.'})
        if reported_rider.user_id == user.pk:
            raise ValidationError('You cannot report yourself.')
        reported_passenger = None
    elif reporter_role == 'RIDER':
        reporter = RiderProfile.objects.filter(user=user).first()
        if reporter is None:
            raise ValidationError('A rider profile is required to report an incident.')
        reported_passenger = PassengerProfile.objects.filter(pk=values.get('reported_passenger_id')).first()
        if reported_passenger is None:
            raise ValidationError({'reported_passenger_id': 'Select an existing passenger.'})
        if reported_passenger.user_id == user.pk:
            raise ValidationError('You cannot report yourself.')
        reported_rider = None
    else:
        raise ValidationError('Only riders and passengers can report incidents.')

    trip = None
    trip_id = values.get('trip_id')
    if trip_id is not None:
        trip = Trip.objects.filter(pk=trip_id).first()
        if trip is None:
            raise ValidationError({'trip_id': 'Select an existing trip.'})
        is_valid_trip = (
            trip.passenger_id == reporter.pk and trip.rider_id == reported_rider.pk
            if reporter_role == 'PASSENGER'
            else trip.rider_id == reporter.pk and trip.passenger_id == reported_passenger.pk
        )
        if not is_valid_trip:
            raise ValidationError('The selected trip must include both the reporter and reported party.')

    incident = Incident.objects.create(
        reported_by=user,
        reporter_role=reporter_role,
        reported_rider=reported_rider,
        reported_passenger=reported_passenger,
        trip=trip,
        incident_type=values['incident_type'],
        category=values['category'],
        severity=values['severity'],
        description=values['description'],
        incident_at=values['incident_at'],
        location_description=values.get('location_description', ''),
        latitude=values.get('latitude'),
        longitude=values.get('longitude'),
    )
    IncidentStatusHistory.objects.create(
        incident=incident,
        previous_status='',
        new_status='SUBMITTED',
        changed_by=user,
        reason='Incident submitted.',
    )
    _activity(incident, 'SUBMITTED', user, 'Incident report submitted.')
    _notify(
        user,
        notification_type='INCIDENT_REPORTED',
        title='Incident report submitted',
        message='Your incident report was submitted for review.',
        deduplication_key=f'incident:{incident.pk}:submitted:reporter',
        incident=incident,
    )
    transaction.on_commit(lambda: _notify_admins(incident))
    return incident


@transaction.atomic
def add_evidence(incident, user, uploaded_file, *, evidence_type, content_type, description='', information_request=None):
    evidence = IncidentEvidence.objects.create(
        incident=incident,
        uploaded_by=user,
        file=uploaded_file,
        evidence_type=evidence_type,
        content_type=content_type,
        file_size=uploaded_file.size,
        description=description,
        information_request=information_request,
    )
    _activity(incident, 'EVIDENCE_UPLOADED', user, 'Evidence submitted for review.')
    if information_request:
        _activity(incident, 'INFORMATION_SUBMITTED', user, 'Additional information submitted.')
    return evidence


@transaction.atomic
def assign_incident(incident, administrator, assignee):
    if incident.status in {'RESOLVED', 'REJECTED', 'CLOSED'}:
        raise ValidationError('A finalized incident cannot be assigned.')
    if not assignee.is_active or not (assignee.is_staff or assignee.is_superuser):
        raise ValidationError({'assigned_admin_id': 'The assignee must be an active administrator.'})
    incident.assigned_admin = assignee
    incident.save(update_fields=['assigned_admin', 'updated_at'])
    activity = _activity(incident, 'ADMIN_ASSIGNED', administrator, 'Incident assigned to an administrator.')
    _notify(
        assignee,
        notification_type='INCIDENT_ASSIGNED',
        title='Incident assigned',
        message='An incident has been assigned to you for review.',
        deduplication_key=f'incident:{incident.pk}:assigned:{activity.pk}',
        incident=incident,
    )
    return incident


@transaction.atomic
def change_incident_status(incident, administrator, new_status, reason='', *, resolution_summary='', notify=True):
    if new_status not in STATUS_TRANSITIONS.get(incident.status, set()):
        raise ValidationError({'status': f'Cannot change incident status from {incident.status} to {new_status}.'})
    if new_status == 'REJECTED' and not reason.strip():
        raise ValidationError({'reason': 'A rejection explanation is required.'})
    if new_status == 'RESOLVED' and not resolution_summary.strip():
        raise ValidationError({'resolution_summary': 'A resolution summary is required.'})

    previous_status = incident.status
    incident.status = new_status
    update_fields = ['status', 'updated_at']
    if new_status == 'RESOLVED':
        incident.resolved_at = timezone.now()
        incident.resolution_summary = resolution_summary
        incident.reporter_status_message = resolution_summary
        update_fields.extend(['resolved_at', 'resolution_summary', 'reporter_status_message'])
    elif new_status == 'REJECTED':
        incident.reporter_status_message = reason.strip()
        update_fields.append('reporter_status_message')
    elif new_status == 'CLOSED':
        incident.closed_at = timezone.now()
        update_fields.append('closed_at')
    incident.save(update_fields=update_fields)
    IncidentStatusHistory.objects.create(
        incident=incident,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=administrator,
        reason=reason,
    )
    activity_type = {
        'INVESTIGATING': 'INVESTIGATION_STARTED',
        'RESOLVED': 'RESOLVED',
        'REJECTED': 'REJECTED',
        'CLOSED': 'CLOSED',
    }.get(new_status)
    if activity_type:
        _activity(
            incident, activity_type, administrator,
            f'Incident status changed to {new_status.lower().replace("_", " ")}.',
            internal=new_status == 'REJECTED',
        )

    if notify:
        notification_type = {
            'RESOLVED': 'INCIDENT_RESOLVED',
            'REJECTED': 'INCIDENT_REJECTED',
            'CLOSED': 'INCIDENT_CLOSED',
        }.get(new_status, 'INCIDENT_STATUS_UPDATED')
        _notify(
            incident.reported_by,
            notification_type=notification_type,
            title='Incident status updated',
            message=f'Your incident report status is now {new_status.lower().replace("_", " ")}.',
            deduplication_key=f'incident:{incident.pk}:status:{new_status.lower()}',
            incident=incident,
        )
    return incident


@transaction.atomic
def request_information(incident, administrator, request_text, due_at=None):
    if incident.status not in {'SUBMITTED', 'UNDER_REVIEW', 'INVESTIGATING', 'AWAITING_INFORMATION'}:
        raise ValidationError('Additional information cannot be requested for a closed incident.')
    information_request = IncidentInformationRequest.objects.create(
        incident=incident,
        requested_by=administrator,
        request_text=request_text,
        due_at=due_at,
    )
    if incident.status != 'AWAITING_INFORMATION':
        change_incident_status(
            incident,
            administrator,
            'AWAITING_INFORMATION',
            'Additional information requested.',
            notify=False,
        )
    activity = _activity(incident, 'INFORMATION_REQUESTED', administrator, 'Additional information was requested.')
    _notify(
        incident.reported_by,
        notification_type='INCIDENT_INFORMATION_REQUESTED',
        title='Additional information requested',
        message='Please review the information request on your incident report.',
        deduplication_key=f'incident:{incident.pk}:info-request:{information_request.pk}:{activity.pk}',
        incident=incident,
    )
    return information_request


@transaction.atomic
def respond_to_information_request(incident, information_request, reporter, response_text):
    if information_request.incident_id != incident.pk or information_request.responded_at is not None:
        raise ValidationError('This information request is not available for a response.')
    if incident.status != 'AWAITING_INFORMATION':
        raise ValidationError('The incident is not awaiting additional information.')
    information_request.response_text = response_text
    information_request.responded_by = reporter
    information_request.responded_at = timezone.now()
    information_request.save(update_fields=['response_text', 'responded_by', 'responded_at'])
    _activity(incident, 'INFORMATION_SUBMITTED', reporter, 'Additional information submitted.')
    _notify_relevant_admins(
        incident,
        notification_type='INCIDENT_INFORMATION_SUBMITTED',
        title='Incident information submitted',
        message='The reporter submitted a response to an information request.',
        deduplication_key=f'incident:{incident.pk}:info-response:{information_request.pk}',
    )
    if incident.status == 'AWAITING_INFORMATION':
        change_incident_status(
            incident,
            reporter,
            'INVESTIGATING',
            'Reporter submitted requested information.',
            notify=False,
        )
    return information_request


@transaction.atomic
def review_evidence(evidence, administrator, decision, notes=''):
    if evidence.verification_status != 'PENDING':
        raise ValidationError('Evidence has already been reviewed.')
    evidence.verification_status = decision
    evidence.reviewed_by = administrator
    evidence.reviewed_at = timezone.now()
    evidence.review_notes = notes
    evidence.save(update_fields=[
        'verification_status', 'reviewed_by', 'reviewed_at', 'review_notes',
    ])
    _activity(evidence.incident, 'EVIDENCE_REVIEWED', administrator, 'Submitted evidence was reviewed.', internal=True)
    _notify(
        evidence.incident.reported_by,
        notification_type='INCIDENT_EVIDENCE_REVIEWED',
        title='Incident evidence reviewed',
        message='Evidence on your incident report has been reviewed.',
        deduplication_key=f'incident:{evidence.incident_id}:evidence:{evidence.pk}:reviewed',
        incident=evidence.incident,
    )
    return evidence
