import re
from io import BytesIO
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from notifications.models import Notification
from passengers.models import PassengerProfile
from riders.models import RiderProfile
from trips.models import Trip

from .models import Incident, IncidentEvidence, IncidentStatusHistory

User = get_user_model()


class IncidentApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.passenger_user = User.objects.create_user(
            username='incident_passenger', password='StrongPass123!', role='PASSENGER',
        )
        self.other_passenger_user = User.objects.create_user(
            username='incident_other_passenger', password='StrongPass123!', role='PASSENGER',
        )
        self.rider_user = User.objects.create_user(
            username='incident_rider', password='StrongPass123!', role='RIDER',
        )
        self.other_rider_user = User.objects.create_user(
            username='incident_other_rider', password='StrongPass123!', role='RIDER',
        )
        self.admin = User.objects.create_user(
            username='incident_admin', password='StrongPass123!', role='ADMIN', is_staff=True,
        )
        self.passenger = PassengerProfile.objects.create(
            user=self.passenger_user, passenger_id='ZUGU-P-INCIDENT-1', district='Kampala',
        )
        self.other_passenger = PassengerProfile.objects.create(
            user=self.other_passenger_user, passenger_id='ZUGU-P-INCIDENT-2', district='Wakiso',
        )
        self.rider = RiderProfile.objects.create(
            user=self.rider_user, national_id='INCIDENT-RIDER-1', district='Kampala',
        )
        self.other_rider = RiderProfile.objects.create(
            user=self.other_rider_user, national_id='INCIDENT-RIDER-2', district='Wakiso',
        )
        self.trip = Trip.objects.create(
            trip_id='ZUGU-TRIP-INCIDENT-1',
            passenger=self.passenger,
            rider=self.rider,
            pickup_location='Kampala Road',
            pickup_latitude='0.313600',
            pickup_longitude='32.581100',
            destination_location='Ntinda',
            destination_latitude='0.347600',
            destination_longitude='32.610500',
        )
        self.client.force_authenticate(self.passenger_user)

    def incident_payload(self, **overrides):
        payload = {
            'reported_rider_id': self.rider.pk,
            'incident_type': 'UNSAFE_RIDING',
            'category': 'TRAFFIC',
            'severity': 'HIGH',
            'description': 'The rider drove dangerously near a junction.',
            'incident_at': timezone.now().isoformat(),
            'location_description': 'Kampala Road',
            'latitude': '0.313600',
            'longitude': '32.581100',
        }
        payload.update(overrides)
        return payload

    def submit(self, payload=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post('/api/incidents/', payload or self.incident_payload(), format='json')

    def post_and_commit(self, path, payload, format='json'):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(path, payload, format=format)

    def test_passenger_report_derives_reporter_and_generates_unique_reference(self):
        response = self.submit(self.incident_payload(
            trip_id=self.trip.pk,
            reported_by=self.other_passenger_user.pk,
            reporter_role='RIDER',
        ))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        incident = Incident.objects.get()
        self.assertEqual(incident.reported_by, self.passenger_user)
        self.assertEqual(incident.reporter_role, 'PASSENGER')
        self.assertEqual(incident.trip, self.trip)
        self.assertRegex(incident.incident_reference, re.compile(r'^ZUG-INC-\d{4}-\d{6,}$'))
        self.assertTrue(IncidentStatusHistory.objects.filter(
            incident=incident, previous_status='', new_status='SUBMITTED',
        ).exists())
        self.assertTrue(Notification.objects.filter(
            recipient=self.passenger_user, notification_type='INCIDENT_REPORTED',
        ).exists())
        self.assertTrue(Notification.objects.filter(
            recipient=self.admin, notification_type='INCIDENT_REPORTED',
        ).exists())

    def test_jwt_authentication_can_submit_report(self):
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(self.passenger_user)}')
        response = self.submit()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Incident.objects.get().reported_by, self.passenger_user)

    def test_notification_failure_does_not_undo_report(self):
        with patch(
            'notifications.services.notification_service.create_notification',
            side_effect=RuntimeError('notification unavailable'),
        ), patch('notifications.services.notification_service.logger.exception'):
            response = self.submit()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Incident.objects.filter(reported_by=self.passenger_user).exists())

    def test_rider_can_report_passenger_without_trip(self):
        self.client.force_authenticate(self.rider_user)
        response = self.submit({
            'reported_passenger_id': self.passenger.pk,
            'incident_type': 'HARASSMENT',
            'description': 'An incident occurred.',
            'incident_at': timezone.now().isoformat(),
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        incident = Incident.objects.get()
        self.assertEqual(incident.reporter_role, 'RIDER')
        self.assertEqual(incident.reported_passenger, self.passenger)
        self.assertIsNone(incident.trip)

    def test_trip_must_include_reporter_and_reported_party(self):
        response = self.submit(self.incident_payload(
            trip_id=self.trip.pk,
            reported_rider_id=self.other_rider.pk,
        ))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Incident.objects.exists())

    def test_invalid_role_self_report_and_anonymous_submission_are_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post('/api/incidents/', self.incident_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self_profile = RiderProfile.objects.create(
            user=self.passenger_user, national_id='INCIDENT-SELF-RIDER', district='Kampala',
        )
        self.client.force_authenticate(self.passenger_user)
        response = self.client.post(
            '/api/incidents/',
            self.incident_payload(reported_rider_id=self_profile.pk),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        rider_as_passenger = PassengerProfile.objects.create(
            user=self.rider_user,
            passenger_id='ZUGU-P-INCIDENT-SELF',
        )
        self.client.force_authenticate(self.rider_user)
        response = self.client.post('/api/incidents/', {
            'reported_passenger_id': rider_as_passenger.pk,
            'incident_type': 'THEFT',
            'description': 'Self report attempt',
            'incident_at': timezone.now().isoformat(),
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(None)
        self.assertEqual(
            self.client.post('/api/incidents/', {}).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_reported_party_cannot_access_report_or_admin_endpoints(self):
        response = self.submit()
        incident_id = response.data['data']['id']
        self.client.force_authenticate(self.rider_user)
        self.assertEqual(self.client.get(f'/api/incidents/{incident_id}/').status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get('/api/incidents/admin/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(f'/api/incidents/{incident_id}/activities/').status_code, status.HTTP_404_NOT_FOUND)

    def test_reporter_cannot_change_protected_fields(self):
        response = self.submit()
        incident_id = response.data['data']['id']
        response = self.client.patch(f'/api/incidents/{incident_id}/', {
            'status': 'RESOLVED',
            'assigned_admin': self.admin.pk,
            'reported_by': self.other_passenger_user.pk,
            'description': 'Updated description',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        incident = Incident.objects.get(pk=incident_id)
        self.assertEqual(incident.status, 'SUBMITTED')
        self.assertIsNone(incident.assigned_admin)
        self.assertEqual(incident.reported_by, self.passenger_user)
        self.assertEqual(incident.description, 'Updated description')

    def test_private_evidence_validation_access_and_review(self):
        response = self.submit()
        incident_id = response.data['data']['id']
        invalid = SimpleUploadedFile('payload.exe', b'MZ\x00bad', content_type='application/octet-stream')
        response = self.client.post(f'/api/incidents/{incident_id}/evidence/', {'file': invalid}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        mismatched = SimpleUploadedFile('proof.jpg', b'\x89PNG\r\n\x1a\nnot-an-image', content_type='image/jpeg')
        response = self.client.post(
            f'/api/incidents/{incident_id}/evidence/',
            {'file': mismatched},
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        image_buffer = BytesIO()
        Image.new('RGB', (2, 2), color='red').save(image_buffer, format='PNG')
        image = SimpleUploadedFile('proof.png', image_buffer.getvalue(), content_type='image/png')
        response = self.client.post(
            f'/api/incidents/{incident_id}/evidence/',
            {'file': image, 'description': 'Photo evidence'},
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        evidence = IncidentEvidence.objects.get()
        self.assertNotIn('file', response.data['data'])
        self.assertFalse(evidence.file.path.startswith(str(settings.MEDIA_ROOT)))
        self.client.force_authenticate(self.rider_user)
        self.assertEqual(
            self.client.get(f'/api/incidents/evidence/{evidence.pk}/download/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self.client.get(f'/api/incidents/evidence/{evidence.pk}/download/').status_code,
            status.HTTP_200_OK,
        )
        response = self.client.post(f'/api/incidents/evidence/{evidence.pk}/review/', {
            'decision': 'APPROVED',
            'notes': 'Image is readable.',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        evidence.refresh_from_db()
        self.assertEqual(evidence.verification_status, 'APPROVED')
        evidence.file.delete(save=False)

    @override_settings(INCIDENT_MAX_EVIDENCE_SIZE=4)
    def test_oversized_evidence_is_rejected(self):
        response = self.submit()
        incident_id = response.data['data']['id']
        oversized = SimpleUploadedFile('oversized.pdf', b'%PDF-123', content_type='application/pdf')
        response = self.client.post(
            f'/api/incidents/{incident_id}/evidence/',
            {'file': oversized},
            format='multipart',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(IncidentEvidence.objects.exists())

    def test_admin_investigation_information_resolution_and_statistics(self):
        response = self.submit()
        incident_id = response.data['data']['id']
        self.client.force_authenticate(self.admin)
        response = self.post_and_commit(f'/api/incidents/admin/{incident_id}/assign/', {
            'assigned_admin_id': self.admin.pk,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.post_and_commit(f'/api/incidents/admin/{incident_id}/status/', {
            'status': 'UNDER_REVIEW',
            'reason': 'Initial review started.',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.post_and_commit(f'/api/incidents/admin/{incident_id}/status/', {
            'status': 'INVESTIGATING',
            'reason': 'Review started.',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.post_and_commit(f'/api/incidents/admin/{incident_id}/request-information/', {
            'request_text': 'Please provide the time of the incident.',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        request_id = response.data['data']['id']
        self.assertTrue(Notification.objects.filter(
            recipient=self.passenger_user,
            notification_type='INCIDENT_INFORMATION_REQUESTED',
        ).exists())
        self.client.force_authenticate(self.passenger_user)
        response = self.post_and_commit(
            f'/api/incidents/{incident_id}/information-requests/{request_id}/respond/',
            {'response_text': 'It happened around noon.'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Notification.objects.filter(
            recipient=self.admin,
            notification_type='INCIDENT_INFORMATION_SUBMITTED',
        ).exists())
        self.client.force_authenticate(self.admin)
        response = self.post_and_commit(f'/api/incidents/admin/{incident_id}/resolve/', {
            'resolution_summary': 'The safety concern was reviewed and addressed.',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.post_and_commit(f'/api/incidents/admin/{incident_id}/close/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        incident = Incident.objects.get(pk=incident_id)
        self.assertEqual(incident.status, 'CLOSED')
        self.assertEqual(incident.status_history.count(), 7)
        response = self.client.get('/api/incidents/admin/statistics/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total_incidents'], 1)
        self.assertEqual(response.data['data']['by_status'], [{'key': 'CLOSED', 'count': 1}])
        self.assertIsNotNone(response.data['data']['average_resolution_minutes'])
        self.client.force_authenticate(self.passenger_user)
        response = self.client.get(f'/api/incidents/{incident_id}/')
        self.assertEqual(
            response.data['data']['reporter_status_message'],
            'The safety concern was reviewed and addressed.',
        )

    def test_rejection_explanation_is_shown_only_to_reporter(self):
        response = self.submit()
        incident_id = response.data['data']['id']
        self.client.force_authenticate(self.admin)
        response = self.client.post(f'/api/incidents/admin/{incident_id}/reject/', {
            'reason': 'Please submit a report with more detail.',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(self.passenger_user)
        response = self.client.get(f'/api/incidents/{incident_id}/')
        self.assertEqual(
            response.data['data']['reporter_status_message'],
            'Please submit a report with more detail.',
        )
        self.assertEqual(response.data['data']['status'], 'REJECTED')

    def test_invalid_transition_and_rejection_without_reason_are_rejected(self):
        incident = Incident.objects.create(
            reported_by=self.passenger_user,
            reporter_role='PASSENGER',
            reported_rider=self.rider,
            incident_type='OTHER',
            category='OTHER',
            severity='LOW',
            description='Report.',
            incident_at=timezone.now(),
        )
        self.client.force_authenticate(self.admin)
        response = self.client.post(f'/api/incidents/admin/{incident.pk}/close/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.post(f'/api/incidents/admin/{incident.pk}/reject/', {'reason': ''}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        incident.refresh_from_db()
        self.assertEqual(incident.status, 'SUBMITTED')
