from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from notifications.models import Notification, NotificationDelivery
from passengers.models import PassengerEmergencyContact, PassengerProfile
from riders.models import EmergencyContact as RiderEmergencyContact
from riders.models import RiderProfile
from trips.models import Trip, TripLocation

from .models import (
    EmergencyActivity,
    EmergencyAlert,
    EmergencyContactNotification,
    EmergencyLocationUpdate,
)

User = get_user_model()


class EmergencyApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(
            username='sos_admin',
            password='StrongPass123!',
            role='ADMIN',
            is_staff=True,
        )
        self.rider_user = User.objects.create_user(
            username='sos_rider',
            password='StrongPass123!',
            role='RIDER',
        )
        self.passenger_user = User.objects.create_user(
            username='sos_passenger',
            password='StrongPass123!',
            role='PASSENGER',
        )
        self.other_user = User.objects.create_user(
            username='sos_other',
            password='StrongPass123!',
            role='PASSENGER',
        )
        self.rider = RiderProfile.objects.create(
            user=self.rider_user,
            national_id='SOS-RIDER-1',
            status='VERIFIED',
        )
        self.passenger = PassengerProfile.objects.create(
            user=self.passenger_user,
            passenger_id='SOS-PASSENGER-1',
        )
        self.other_passenger = PassengerProfile.objects.create(
            user=self.other_user,
            passenger_id='SOS-PASSENGER-2',
        )
        self.trip = Trip.objects.create(
            trip_id='ZUGU-TRIP-SOS-1',
            passenger=self.passenger,
            rider=self.rider,
            pickup_location='Kampala',
            pickup_latitude='0.313600',
            pickup_longitude='32.581100',
            destination_location='Ntinda',
            destination_latitude='0.347600',
            destination_longitude='32.610500',
            status='IN_PROGRESS',
        )
        self.rider_contact = RiderEmergencyContact.objects.create(
            rider=self.rider,
            name='Rider contact',
            relationship='Sibling',
            phone_number='+256 700 111 222',
        )
        self.passenger_contact = PassengerEmergencyContact.objects.create(
            passenger=self.passenger,
            full_name='Passenger contact',
            relationship='Parent',
            phone_number='bad number',
        )

    def trigger(self, user, payload=None, key=None):
        self.client.force_authenticate(user)
        headers = {'HTTP_IDEMPOTENCY_KEY': key} if key else {}
        return self.client.post(
            '/api/emergency/trigger/',
            payload or {},
            format='json',
            **headers,
        )

    def test_rider_sos_without_trip_or_location_and_idempotent_retry(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.trigger(self.rider_user, {'category': 'ROBBERY'}, 'client-sos-1')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        alert = EmergencyAlert.objects.get()
        self.assertEqual(alert.reporter, self.rider_user)
        self.assertIsNone(alert.trip)
        self.assertIsNone(alert.latitude)
        self.assertEqual(alert.emergency_reference, f'ZUG-SOS-{alert.pk:06d}')
        self.assertEqual(alert.status, 'ACTIVE')
        self.assertTrue(EmergencyActivity.objects.filter(
            emergency=alert,
            action='TRIGGERED',
        ).exists())
        self.assertEqual(
            EmergencyContactNotification.objects.filter(emergency=alert).count(),
            1,
        )
        attempt = EmergencyContactNotification.objects.get(emergency=alert)
        self.assertEqual(attempt.delivery_status, 'FAILED')
        self.assertNotIn('contact_phone_number', response.data['data'])

        retry = self.trigger(self.rider_user, {'category': 'ROBBERY'}, 'client-sos-1')
        self.assertEqual(retry.status_code, status.HTTP_200_OK)
        self.assertEqual(EmergencyAlert.objects.count(), 1)

    def test_duplicate_submission_without_idempotency_header_is_deduplicated(self):
        first = self.trigger(self.rider_user, {'category': 'THREAT'})
        second = self.trigger(self.rider_user, {'category': 'THREAT'})
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(EmergencyAlert.objects.count(), 1)

    def test_passenger_sos_with_trip_and_supplied_location(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.trigger(
                self.passenger_user,
                {
                    'trip_id': self.trip.trip_id,
                    'category': 'ACCIDENT',
                    'latitude': '0.313600',
                    'longitude': '32.581100',
                    'location_accuracy': '8.5',
                },
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        alert = EmergencyAlert.objects.get()
        self.assertEqual(alert.reporter_id, self.passenger_user.pk)
        self.assertEqual(alert.trip, self.trip)
        self.assertEqual(alert.locations.get().source, 'GPS')
        self.assertEqual(
            EmergencyContactNotification.objects.get(emergency=alert).delivery_status,
            'FAILED',
        )

    def test_sos_uses_latest_trip_location_when_current_location_is_missing(self):
        old_location = TripLocation.objects.create(
            trip=self.trip,
            latitude='0.300000',
            longitude='32.500000',
            accuracy='12.00',
            recorded_at=timezone.now() - timedelta(minutes=10),
        )
        response = self.trigger(
            self.rider_user,
            {'trip_id': self.trip.trip_id, 'cannot_safely_provide_details': True},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        alert = EmergencyAlert.objects.get()
        location = alert.locations.get()
        self.assertEqual(location.source, 'LAST_KNOWN')
        self.assertEqual(location.recorded_at, old_location.recorded_at)
        self.assertTrue(alert.cannot_safely_provide_details)
        self.assertEqual(alert.description, '')
        self.assertEqual(alert.category, 'OTHER')

    def test_sos_without_trip_uses_reporters_latest_active_trip_location(self):
        location = TripLocation.objects.create(
            trip=self.trip,
            latitude='0.300000',
            longitude='32.500000',
            recorded_at=timezone.now(),
        )
        response = self.trigger(self.passenger_user)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        alert = EmergencyAlert.objects.get()
        self.assertIsNone(alert.trip)
        self.assertEqual(alert.latitude, Decimal('0.300000'))
        self.assertEqual(alert.locations.get().source, 'LAST_KNOWN')

    def test_invalid_trip_and_coordinates_are_rejected(self):
        response = self.trigger(self.rider_user, {'trip_id': 'DOES-NOT-EXIST'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        unrelated_trip = Trip.objects.create(
            trip_id='ZUGU-TRIP-SOS-OTHER',
            passenger=self.other_passenger,
            pickup_location='Kampala',
            pickup_latitude='0.313600',
            pickup_longitude='32.581100',
            destination_location='Ntinda',
            destination_latitude='0.347600',
            destination_longitude='32.610500',
            status='IN_PROGRESS',
        )
        response = self.trigger(
            self.rider_user,
            {'trip_id': unrelated_trip.trip_id},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.trigger(self.rider_user, {'latitude': '91', 'longitude': '32'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.trigger(self.rider_user, {'latitude': '1'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.trigger(
            self.rider_user,
            {
                'latitude': '1',
                'longitude': '32',
                'recorded_at': '2026-11-24T00:00:00',
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(EmergencyAlert.objects.count(), 0)

    def test_unauthenticated_and_wrong_role_cannot_trigger(self):
        response = self.client.post('/api/emergency/trigger/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(self.admin)
        response = self.client.post('/api/emergency/trigger/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unrelated_user_cannot_view_alert_and_trip_participant_gets_limited_view(self):
        alert = EmergencyAlert.objects.create(
            reporter=self.rider_user,
            trip=self.trip,
            category='THREAT',
            description='Confidential report detail',
        )
        self.client.force_authenticate(self.other_user)
        self.assertEqual(
            self.client.get(f'/api/emergency/{alert.pk}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.client.force_authenticate(self.passenger_user)
        response = self.client.get(f'/api/emergency/{alert.pk}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn('description', response.data['data'])

    def test_reporter_can_update_location_and_rate_limit_is_enforced(self):
        alert = EmergencyAlert.objects.create(reporter=self.rider_user)
        self.client.force_authenticate(self.rider_user)
        payload = {
            'latitude': '0.320000',
            'longitude': '32.590000',
            'accuracy': '4.5',
        }
        response = self.client.post(f'/api/emergency/{alert.pk}/location/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['data']['source'], 'GPS')
        second = self.client.post(
            f'/api/emergency/{alert.pk}/location/',
            {'latitude': '0.330000', 'longitude': '32.600000'},
            format='json',
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(alert.activities.count(), 1)

    def test_trip_participant_can_read_but_not_write_location_history(self):
        alert = EmergencyAlert.objects.create(reporter=self.rider_user, trip=self.trip)
        EmergencyLocationUpdate.objects.create(
            emergency=alert,
            latitude='0.310000',
            longitude='32.580000',
        )
        self.client.force_authenticate(self.passenger_user)
        history = self.client.get(f'/api/emergency/{alert.pk}/locations/')
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        update = self.client.post(
            f'/api/emergency/{alert.pk}/location/',
            {'latitude': '0.320000', 'longitude': '32.590000'},
            format='json',
        )
        self.assertEqual(update.status_code, status.HTTP_403_FORBIDDEN)

    def test_reporter_cancellation_and_admin_lifecycle_are_audited(self):
        alert = EmergencyAlert.objects.create(reporter=self.rider_user)
        self.client.force_authenticate(self.rider_user)
        self.assertEqual(
            self.client.post(f'/api/emergency/admin/alerts/{alert.pk}/acknowledge/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        response = self.client.post(f'/api/emergency/{alert.pk}/cancel/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        alert.refresh_from_db()
        self.assertEqual(alert.status, 'CANCELLED')
        self.assertTrue(EmergencyActivity.objects.filter(
            emergency=alert, previous_status='ACTIVE', new_status='CANCELLED',
        ).exists())

        alert = EmergencyAlert.objects.create(reporter=self.passenger_user)
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f'/api/emergency/admin/alerts/{alert.pk}/acknowledge/',
            {},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.post(
            f'/api/emergency/admin/alerts/{alert.pk}/respond/',
            {},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        missing_notes = self.client.post(
            f'/api/emergency/admin/alerts/{alert.pk}/resolve/',
            {},
            format='json',
        )
        self.assertEqual(missing_notes.status_code, status.HTTP_400_BAD_REQUEST)
        resolved = self.client.post(
            f'/api/emergency/admin/alerts/{alert.pk}/resolve/',
            {'notes': 'Emergency assistance completed.'},
            format='json',
        )
        self.assertEqual(resolved.status_code, status.HTTP_200_OK)
        alert.refresh_from_db()
        self.assertEqual(alert.status, 'RESOLVED')
        self.assertEqual(alert.resolution_notes, 'Emergency assistance completed.')
        self.assertEqual(
            EmergencyActivity.objects.filter(emergency=alert).count(),
            3,
        )
        self.client.force_authenticate(self.passenger_user)
        public_detail = self.client.get(f'/api/emergency/{alert.pk}/')
        public_activity = self.client.get(f'/api/emergency/{alert.pk}/activity/')
        self.assertNotIn('resolution_notes', public_detail.data['data'])
        self.assertNotIn('description', public_activity.data['data'][0])

    def test_false_alarm_requires_a_reason_and_non_admin_cannot_manage_admin_api(self):
        alert = EmergencyAlert.objects.create(reporter=self.rider_user)
        self.client.force_authenticate(self.rider_user)
        response = self.client.post(
            f'/api/emergency/admin/alerts/{alert.pk}/false-alarm/',
            {'reason': 'mistaken trigger'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f'/api/emergency/admin/alerts/{alert.pk}/false-alarm/',
            {},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.post(
            f'/api/emergency/admin/alerts/{alert.pk}/false-alarm/',
            {'reason': 'User confirmed it was accidental.'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_notification_failure_does_not_undo_emergency(self):
        with patch(
            'notifications.services.notification_service.schedule_notification',
            side_effect=RuntimeError('notification system unavailable'),
        ), patch(
            'emergency.services.emergency_service.logger.exception',
        ), self.captureOnCommitCallbacks(execute=True):
            response = self.trigger(self.rider_user, {'category': 'MEDICAL'})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(EmergencyAlert.objects.count(), 1)

    def test_redis_delivery_failure_keeps_emergency_and_records_failure(self):
        with patch(
            'notifications.services.delivery_service.get_channel_layer',
            side_effect=RuntimeError('Redis unavailable'),
        ), self.captureOnCommitCallbacks(execute=True):
            response = self.trigger(self.rider_user, {'category': 'MEDICAL'})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        emergency = EmergencyAlert.objects.get()
        notifications = Notification.objects.filter(
            notification_type='EMERGENCY_ALERT',
            data__emergency_id=emergency.pk,
        )
        self.assertTrue(notifications.exists())
        websocket_failures = NotificationDelivery.objects.filter(
            notification__in=notifications,
            channel='WEBSOCKET',
            status='FAILED',
        )
        self.assertEqual(websocket_failures.count(), notifications.count())
        self.assertEqual(
            NotificationDelivery.objects.filter(
                notification__in=notifications,
                channel='IN_APP',
                status='SENT',
            ).count(),
            notifications.count(),
        )

    def test_contact_is_marked_sent_only_after_provider_confirms(self):
        with patch(
            'emergency.services.emergency_service._sms_provider',
        ) as provider_factory, self.captureOnCommitCallbacks(execute=True):
            provider_factory.return_value.send.return_value = {
                'success': True,
                'provider_reference': 'sms-confirmed-1',
            }
            response = self.trigger(self.rider_user, {'category': 'MEDICAL'})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        attempt = EmergencyContactNotification.objects.get()
        self.assertEqual(attempt.delivery_status, 'SENT')
        self.assertEqual(attempt.provider_reference, 'sms-confirmed-1')
        self.assertIsNotNone(attempt.delivered_at)

    @override_settings(EMERGENCY_LOCATION_RETENTION_DAYS=1)
    def test_retention_command_purges_only_closed_alert_locations(self):
        closed_alert = EmergencyAlert.objects.create(
            reporter=self.rider_user,
            status='RESOLVED',
            latitude='0.310000',
            longitude='32.580000',
            last_known_location_at=timezone.now() - timedelta(days=2),
        )
        EmergencyLocationUpdate.objects.create(
            emergency=closed_alert,
            latitude='0.310000',
            longitude='32.580000',
            recorded_at=timezone.now() - timedelta(days=2),
        )
        EmergencyActivity.objects.create(
            emergency=closed_alert,
            action='RESOLVED',
            new_status='RESOLVED',
        )
        active_alert = EmergencyAlert.objects.create(
            reporter=self.passenger_user,
            latitude='0.320000',
            longitude='32.590000',
        )
        EmergencyLocationUpdate.objects.create(
            emergency=active_alert,
            latitude='0.320000',
            longitude='32.590000',
        )
        EmergencyAlert.objects.filter(pk=closed_alert.pk).update(
            updated_at=timezone.now() - timedelta(days=2),
        )
        call_command('purge_expired_locations')
        closed_alert.refresh_from_db()
        active_alert.refresh_from_db()
        self.assertFalse(closed_alert.locations.exists())
        self.assertIsNone(closed_alert.latitude)
        self.assertEqual(closed_alert.status, 'RESOLVED')
        self.assertTrue(closed_alert.activities.exists())
        self.assertTrue(active_alert.locations.exists())

    def test_notifications_target_trip_participant_and_active_administrators(self):
        with patch(
            'notifications.services.notification_service.schedule_notification',
        ) as schedule, self.captureOnCommitCallbacks(execute=True):
            response = self.trigger(
                self.rider_user,
                {
                    'trip_id': self.trip.trip_id,
                    'latitude': '0.313600',
                    'longitude': '32.581100',
                },
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        recipients = {call.args[0].pk for call in schedule.call_args_list}
        self.assertEqual(recipients, {self.passenger_user.pk, self.admin.pk})
        payloads = [call.kwargs['data'] for call in schedule.call_args_list]
        self.assertTrue(all(payload['emergency_reference'].startswith('ZUG-SOS-') for payload in payloads))
        self.assertTrue(all(payload['latitude'] == 0.3136 for payload in payloads))

    def test_duplicate_existing_contact_numbers_are_not_notified_twice(self):
        RiderEmergencyContact.objects.create(
            rider=self.rider,
            name='Duplicate number',
            relationship='Friend',
            phone_number='+256 700 111 222',
        )
        with self.captureOnCommitCallbacks(execute=True):
            response = self.trigger(self.rider_user)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        emergency = EmergencyAlert.objects.get()
        self.assertEqual(EmergencyContactNotification.objects.filter(emergency=emergency).count(), 1)


class EmergencyWebsocketTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.rider_user = User.objects.create_user(
            username='ws_sos_rider',
            password='StrongPass123!',
            role='RIDER',
        )
        self.passenger_user = User.objects.create_user(
            username='ws_sos_passenger',
            password='StrongPass123!',
            role='PASSENGER',
        )
        self.rider = RiderProfile.objects.create(user=self.rider_user, national_id='SOS-WS-RIDER')
        self.passenger = PassengerProfile.objects.create(
            user=self.passenger_user,
            passenger_id='SOS-WS-PASSENGER',
        )
        self.trip = Trip.objects.create(
            trip_id='ZUGU-TRIP-SOS-WS',
            passenger=self.passenger,
            rider=self.rider,
            pickup_location='Kampala',
            pickup_latitude='0.313600',
            pickup_longitude='32.581100',
            destination_location='Ntinda',
            destination_latitude='0.347600',
            destination_longitude='32.610500',
            status='IN_PROGRESS',
        )
        self.alert = EmergencyAlert.objects.create(
            reporter=self.rider_user,
            trip=self.trip,
            category='THREAT',
        )
        self.unrelated = User.objects.create_user(
            username='ws_sos_unrelated',
            password='StrongPass123!',
            role='RIDER',
        )

    def _token(self, user):
        return str(RefreshToken.for_user(user).access_token)

    def test_authenticated_reporter_location_broadcasts_to_trip_participant(self):
        from config.asgi import application

        rider_token = self._token(self.rider_user)
        passenger_token = self._token(self.passenger_user)

        async def run():
            path = f'/ws/emergency/{self.alert.pk}/tracking/?token={rider_token}'
            reporter = WebsocketCommunicator(application, path)
            passenger = WebsocketCommunicator(
                application,
                f'/ws/emergency/{self.alert.pk}/tracking/?token={passenger_token}',
            )
            reporter_connected, _ = await reporter.connect()
            passenger_connected, _ = await passenger.connect()
            self.assertTrue(reporter_connected)
            self.assertTrue(passenger_connected)
            await reporter.send_json_to({
                'type': 'location_update',
                'latitude': 0.32,
                'longitude': 32.59,
                'accuracy': 7.0,
                'recorded_at': timezone.now().isoformat(),
            })
            message = await passenger.receive_json_from(timeout=3)
            self.assertEqual(message['type'], 'emergency_location')
            self.assertEqual(message['emergency_id'], self.alert.pk)
            self.assertEqual(message['latitude'], 0.32)
            self.assertEqual(await EmergencyLocationUpdate.objects.filter(emergency=self.alert).acount(), 1)
            await reporter.disconnect()
            await passenger.disconnect()

        async_to_sync(run)()

    def test_invalid_connection_and_nonreporter_location_write_are_rejected(self):
        from config.asgi import application

        unrelated_token = self._token(self.unrelated)
        passenger_token = self._token(self.passenger_user)

        async def run():
            unauthenticated = WebsocketCommunicator(
                application,
                f'/ws/emergency/{self.alert.pk}/tracking/',
            )
            unauthenticated_connected, _ = await unauthenticated.connect()
            self.assertFalse(unauthenticated_connected)

            unauthorized = WebsocketCommunicator(
                application,
                f'/ws/emergency/{self.alert.pk}/tracking/?token={unrelated_token}',
            )
            connected, _ = await unauthorized.connect()
            self.assertFalse(connected)

            passenger = WebsocketCommunicator(
                application,
                f'/ws/emergency/{self.alert.pk}/tracking/?token={passenger_token}',
            )
            connected, _ = await passenger.connect()
            self.assertTrue(connected)
            await passenger.send_json_to({
                'type': 'location_update',
                'latitude': 0.32,
                'longitude': 32.59,
            })
            error = await passenger.receive_json_from(timeout=3)
            self.assertEqual(error['type'], 'error')
            self.assertEqual(await EmergencyLocationUpdate.objects.filter(emergency=self.alert).acount(), 0)
            await passenger.disconnect()

        async_to_sync(run)()

    def test_invalid_websocket_coordinates_are_rejected(self):
        from config.asgi import application

        rider_token = self._token(self.rider_user)

        async def run():
            communicator = WebsocketCommunicator(
                application,
                f'/ws/emergency/{self.alert.pk}/tracking/?token={rider_token}',
            )
            connected, _ = await communicator.connect()
            self.assertTrue(connected)
            await communicator.send_json_to({
                'type': 'location_update',
                'latitude': 91,
                'longitude': 32,
            })
            response = await communicator.receive_json_from(timeout=3)
            self.assertEqual(response['type'], 'error')
            self.assertEqual(await EmergencyLocationUpdate.objects.filter(emergency=self.alert).acount(), 0)
            await communicator.disconnect()

        async_to_sync(run)()
