from unittest.mock import patch
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from django.utils import timezone
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework import status
from rest_framework.test import APITestCase

from config.asgi import application
from passengers.models import PassengerProfile
from notifications.models import Notification
from riders.models import RiderProfile, Motorcycle
from .models import Trip, TripPayment, PromoCode, TripRating


User = get_user_model()


class TripModuleTests(APITestCase):
    def setUp(self):
        self.passenger_user = User.objects.create_user(
            username='passenger', password='StrongPass123!', role='PASSENGER'
        )
        self.rider_user = User.objects.create_user(
            username='rider', password='StrongPass123!', role='RIDER'
        )
        self.other_rider_user = User.objects.create_user(
            username='rider2', password='StrongPass123!', role='RIDER'
        )
        self.admin = User.objects.create_user(
            username='admin', password='StrongPass123!', role='ADMIN', is_staff=True
        )
        self.passenger = PassengerProfile.objects.create(
            user=self.passenger_user,
            passenger_id='ZUGU-P-000001',
            district='Kampala',
        )
        self.rider = RiderProfile.objects.create(
            user=self.rider_user,
            national_id='CM-RIDER-001',
            district='Kampala',
            status='VERIFIED',
            account_status='ACTIVE',
            is_online=True,
            last_latitude='0.313600',
            last_longitude='32.581100',
            last_location_at=timezone.now(),
        )
        self.other_rider = RiderProfile.objects.create(
            user=self.other_rider_user,
            national_id='CM-RIDER-002',
            district='Kampala',
            status='VERIFIED',
            account_status='ACTIVE',
            is_online=True,
            last_latitude='0.313600',
            last_longitude='32.581100',
            last_location_at=timezone.now(),
        )
        self.other_motorcycle = Motorcycle.objects.create(
            rider=self.other_rider,
            registration_number='UAB124A',
            make='Bajaj',
            model='Boxer',
            ownership_type='OWNED',
            is_primary=True,
            is_verified=True,
        )
        self.motorcycle = Motorcycle.objects.create(
            rider=self.rider,
            registration_number='UAB123A',
            make='Honda',
            model='Ace',
            ownership_type='OWNED',
            is_primary=True,
            is_verified=True,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user)

    def request_trip(self):
        self.authenticate(self.passenger_user)
        response = self.client.post('/api/trips/request/', {
            'pickup_location': 'Kampala Road',
            'pickup_latitude': '0.313600',
            'pickup_longitude': '32.581100',
            'destination_location': 'Ntinda',
            'destination_latitude': '0.347600',
            'destination_longitude': '32.610500',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return Trip.objects.get(trip_id=response.data['data']['trip_id'])

    def test_passenger_cannot_cancel_after_rider_starts_trip(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        self.client.post(f'/api/trips/{trip.trip_id}/accept/')
        self.client.post(f'/api/trips/{trip.trip_id}/arrived/')
        self.authenticate(self.passenger_user)
        pin = self.client.post(f'/api/trips/{trip.trip_id}/reveal-pin/')
        self.assertEqual(pin.status_code, status.HTTP_200_OK)
        self.authenticate(self.rider_user)
        verified = self.client.post(
            f'/api/trips/{trip.trip_id}/verify-pin/',
            {'pin': pin.data['data']['verification_pin']},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        started = self.client.post(f'/api/trips/{trip.trip_id}/start/')
        self.assertEqual(started.status_code, status.HTTP_200_OK)

        self.authenticate(self.passenger_user)
        cancelled = self.client.post(
            f'/api/trips/{trip.trip_id}/cancel/',
            {'reason': 'Changed my mind'},
            format='json',
        )
        self.assertEqual(cancelled.status_code, status.HTTP_400_BAD_REQUEST)
        trip.refresh_from_db()
        self.assertEqual(trip.status, 'IN_PROGRESS')

    def test_trip_chat_allows_only_assigned_participants_and_persists_messages(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        accepted = self.client.post(f'/api/trips/{trip.trip_id}/accept/')
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)

        self.authenticate(self.passenger_user)
        sent = self.client.post(
            f'/api/trips/{trip.trip_id}/chat/',
            {'body': 'I am near the main entrance.'},
            format='json',
        )
        self.assertEqual(sent.status_code, status.HTTP_201_CREATED)
        self.assertEqual(sent.data['body'], 'I am near the main entrance.')
        self.assertEqual(sent.data['sender_role'], 'PASSENGER')

        self.authenticate(self.rider_user)
        received = self.client.get(f'/api/trips/{trip.trip_id}/chat/')
        self.assertEqual(received.status_code, status.HTTP_200_OK)
        self.assertTrue(received.data['can_send'])
        self.assertEqual(len(received.data['messages']), 1)

        self.authenticate(self.other_rider_user)
        forbidden = self.client.get(f'/api/trips/{trip.trip_id}/chat/')
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

    def test_trip_chat_is_read_only_after_trip_completion(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        self.client.post(f'/api/trips/{trip.trip_id}/accept/')
        trip.refresh_from_db()
        trip.status = 'COMPLETED'
        trip.save(update_fields=['status'])

        self.authenticate(self.passenger_user)
        history = self.client.get(f'/api/trips/{trip.trip_id}/chat/')
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertFalse(history.data['can_send'])
        blocked = self.client.post(
            f'/api/trips/{trip.trip_id}/chat/',
            {'body': 'Can you hear me?'},
            format='json',
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)

    def test_passenger_trip_list_returns_not_found_without_profile(self):
        user = User.objects.create_user(
            username='passenger-without-profile',
            password='StrongPass123!',
            role='PASSENGER',
        )
        self.authenticate(user)

        response = self.client.get('/api/trips/my-trips/')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['detail'], 'Passenger profile not found.')

    def test_rider_trip_list_returns_not_found_without_profile(self):
        user = User.objects.create_user(
            username='rider-without-profile',
            password='StrongPass123!',
            role='RIDER',
        )
        self.authenticate(user)

        response = self.client.get('/api/trips/rider/my-trips/')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['detail'], 'Rider profile not found.')

    def test_passenger_request_and_duplicate_rejection(self):
        trip = self.request_trip()
        self.assertTrue(trip.trip_id.startswith('ZUGU-TRIP-'))
        self.authenticate(self.passenger_user)
        response = self.client.post('/api/trips/request/', {
            'pickup_location': 'A',
            'pickup_latitude': '0',
            'pickup_longitude': '32',
            'destination_location': 'B',
            'destination_latitude': '1',
            'destination_longitude': '33',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rider_accept_and_two_riders_cannot_accept(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f'/api/trips/{trip.trip_id}/accept/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        trip.refresh_from_db()
        self.assertEqual(trip.status, 'ACCEPTED')
        self.assertTrue(Notification.objects.filter(
            recipient=self.passenger_user,
            notification_type='TRIP_ACCEPTED',
            related_trip=trip,
        ).exists())
        self.authenticate(self.other_rider_user)
        response = self.client.post(f'/api/trips/{trip.trip_id}/accept/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_trip_operation_survives_notification_failure(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        with patch(
            'notifications.services.notification_service.notify_passenger',
            side_effect=RuntimeError('notification unavailable'),
        ), self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f'/api/trips/{trip.trip_id}/accept/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        trip.refresh_from_db()
        self.assertEqual(trip.status, 'ACCEPTED')

    def test_pin_verification_and_lifecycle(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        self.client.post(f'/api/trips/{trip.trip_id}/accept/')
        self.authenticate(self.passenger_user)
        reveal = self.client.post(f'/api/trips/{trip.trip_id}/reveal-pin/')
        self.assertEqual(reveal.status_code, status.HTTP_200_OK)
        pin = reveal.data['data']['verification_pin']

        self.authenticate(self.rider_user)
        arrived = self.client.post(f'/api/trips/{trip.trip_id}/arrived/')
        self.assertEqual(arrived.status_code, status.HTTP_200_OK)
        wrong = self.client.post(f'/api/trips/{trip.trip_id}/verify-pin/', {'pin': '000000'})
        self.assertEqual(wrong.status_code, status.HTTP_400_BAD_REQUEST)
        verified = self.client.post(f'/api/trips/{trip.trip_id}/verify-pin/', {'pin': pin})
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        started = self.client.post(f'/api/trips/{trip.trip_id}/start/')
        self.assertEqual(started.status_code, status.HTTP_200_OK)
        completed = self.client.post(f'/api/trips/{trip.trip_id}/complete/')
        self.assertEqual(completed.status_code, status.HTTP_200_OK)
        trip.refresh_from_db()
        self.assertEqual(trip.status, 'COMPLETED')
        repeat = self.client.post(f'/api/trips/{trip.trip_id}/start/')
        self.assertEqual(repeat.status_code, status.HTTP_400_BAD_REQUEST)

    def test_assigned_rider_location_and_owner_access(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        self.client.post(f'/api/trips/{trip.trip_id}/accept/')
        response = self.client.post(f'/api/trips/{trip.trip_id}/location/', {
            'latitude': '0.313600',
            'longitude': '32.581100',
            'accuracy': '5',
            'speed': '20',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.authenticate(self.passenger_user)
        response = self.client.get(f'/api/trips/{trip.trip_id}/locations/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unassigned_rider_cannot_location_or_accept_duplicate(self):
        trip = self.request_trip()
        self.authenticate(self.other_rider_user)
        response = self.client.post(f'/api/trips/{trip.trip_id}/location/', {
            'latitude': '0',
            'longitude': '32',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_passenger_cancels_with_history(self):
        trip = self.request_trip()
        self.authenticate(self.passenger_user)
        response = self.client.post(f'/api/trips/{trip.trip_id}/cancel/', {
            'reason': 'Plans changed',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        trip.refresh_from_db()
        self.assertEqual(trip.status, 'CANCELLED')
        self.assertTrue(trip.history.filter(new_status='CANCELLED').exists())

    def test_rider_cannot_request_and_invalid_coordinates_rejected(self):
        self.authenticate(self.rider_user)
        response = self.client.post('/api/trips/request/', {
            'pickup_location': 'A',
            'pickup_latitude': '91',
            'pickup_longitude': '32',
            'destination_location': 'B',
            'destination_latitude': '0',
            'destination_longitude': '32',
        }, format='json')
        self.assertIn(response.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_400_BAD_REQUEST))

    def test_passenger_can_get_server_calculated_fare_range(self):
        self.authenticate(self.passenger_user)
        response = self.client.post('/api/trips/fare/estimate/', {
            'pickup_latitude': '0.313600',
            'pickup_longitude': '32.581100',
            'destination_latitude': '0.347600',
            'destination_longitude': '32.610500',
        }, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(
            float(data['maximum_fare']) - float(data['minimum_fare']),
            500.0,
        )
        self.assertGreaterEqual(float(data['minimum_fare']), 1500)
        self.assertEqual(data['currency'], 'UGX')

    def test_dashboard_calculates_real_counts(self):
        trip = self.request_trip()
        self.authenticate(self.passenger_user)
        response = self.client.get('/api/trips/passenger/dashboard/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['total_trips'], 1)


    def test_promo_discount_and_cash_payment_record_are_created(self):
        PromoCode.objects.create(
            code='WELCOME10',
            discount_percent=10,
            max_discount='500',
            usage_limit=10,
        )
        self.authenticate(self.passenger_user)
        response = self.client.post('/api/trips/request/', {
            'pickup_location': 'Kampala Road',
            'pickup_latitude': '0.313600',
            'pickup_longitude': '32.581100',
            'destination_location': 'Ntinda',
            'destination_latitude': '0.347600',
            'destination_longitude': '32.610500',
            'promo_code': 'welcome10',
            'payment_method': 'CASH',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        trip = Trip.objects.get(trip_id=response.data['data']['trip_id'])
        payment = TripPayment.objects.get(trip=trip)
        self.assertGreater(trip.discount_amount, 0)
        self.assertEqual(payment.status, 'PENDING')
        self.assertEqual(payment.method, 'CASH')

    def test_unmatched_trip_expires_after_dispatch_window(self):
        trip = self.request_trip()
        trip.requested_at = timezone.now() - timedelta(minutes=6)
        trip.save(update_fields=['requested_at'])
        self.authenticate(self.passenger_user)
        response = self.client.get('/api/trips/my-trips/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        trip.refresh_from_db()
        self.assertEqual(trip.status, 'EXPIRED')

    def test_scheduled_trip_is_hidden_until_pickup_time(self):
        trip = self.request_trip()
        trip.scheduled_for = timezone.now() + timedelta(hours=2)
        trip.save(update_fields=['scheduled_for'])
        self.authenticate(self.rider_user)
        response = self.client.get('/api/trips/rider/available/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(any(item['trip_id'] == trip.trip_id for item in response.data))

    def test_rider_can_decline_a_request_and_hide_it_from_their_feed(self):
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        response = self.client.post(f'/api/trips/{trip.trip_id}/decline/', {'reason': 'Too far'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.get('/api/trips/rider/available/')
        self.assertFalse(any(item['trip_id'] == trip.trip_id for item in response.data))
        trip.refresh_from_db()
        self.assertEqual(trip.status, 'REQUESTED')

    def test_rider_must_be_online_and_nearby_to_receive_requests(self):
        self.rider.is_online = False
        self.rider.save(update_fields=['is_online'])
        self.authenticate(self.rider_user)
        response = self.client.get('/api/trips/rider/available/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

        self.rider.is_online = True
        self.rider.last_latitude = '0.313600'
        self.rider.last_longitude = '32.581100'
        self.rider.last_location_at = timezone.now()
        self.rider.save()
        trip = self.request_trip()
        self.authenticate(self.rider_user)
        response = self.client.get('/api/trips/rider/available/')
        self.assertTrue(any(item['trip_id'] == trip.trip_id for item in response.data))

    def test_rider_dashboard_calculates_five_percent_zugu_commission(self):
        trip = self.request_trip()
        trip.rider = self.rider
        trip.status = 'COMPLETED'
        trip.final_fare = '3224'
        trip.save()
        payment = TripPayment.objects.get(trip=trip)
        payment.amount = '3224'
        payment.status = 'PAID'
        payment.paid_at = timezone.now()
        payment.save(update_fields=['amount', 'status', 'paid_at', 'updated_at'])

        self.authenticate(self.rider_user)
        response = self.client.get('/api/trips/rider/dashboard/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(data['total_gross_fare'], '3224')
        self.assertEqual(data['zugu_commission_rate'], '0.05')
        self.assertEqual(data['zugu_commission_total'], '161')
        self.assertEqual(data['rider_net_earnings'], '3063')
        self.assertEqual(data['today_zugu_commission'], '161')
        self.assertEqual(data['today_rider_net_earnings'], '3063')

    def test_rider_confirms_cash_payment_after_trip_completion(self):
        trip = self.request_trip()
        trip.rider = self.rider
        trip.motorcycle = self.motorcycle
        trip.status = 'COMPLETED'
        trip.final_fare = trip.estimated_fare
        trip.save()
        self.authenticate(self.rider_user)
        response = self.client.post(f'/api/trips/{trip.trip_id}/payment/confirm-cash/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(TripPayment.objects.get(trip=trip).status, 'PAID')

    def test_passenger_can_rate_completed_trip_only_once(self):
        trip = self.request_trip()
        trip.rider = self.rider
        trip.motorcycle = self.motorcycle
        trip.status = 'COMPLETED'
        trip.save()
        self.authenticate(self.passenger_user)
        response = self.client.post(f'/api/trips/{trip.trip_id}/rate/', {
            'score': 5,
            'comment': 'Great and safe ride.',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(TripRating.objects.get(trip=trip).score, 5)
        duplicate = self.client.post(f'/api/trips/{trip.trip_id}/rate/', {'score': 4}, format='json')
        self.assertEqual(duplicate.status_code, status.HTTP_409_CONFLICT)


class TripTrackingWebSocketTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.passenger_user = User.objects.create_user(
            username='ws_passenger', password='StrongPass123!', role='PASSENGER'
        )
        self.rider_user = User.objects.create_user(
            username='ws_rider', password='StrongPass123!', role='RIDER'
        )
        self.other_user = User.objects.create_user(
            username='ws_other', password='StrongPass123!', role='PASSENGER'
        )
        self.passenger = PassengerProfile.objects.create(
            user=self.passenger_user,
            passenger_id='ZUGU-P-900001',
            account_status='ACTIVE',
        )
        self.rider = RiderProfile.objects.create(
            user=self.rider_user,
            national_id='WS-RIDER-900001',
            status='VERIFIED',
            account_status='ACTIVE',
        )
        self.trip = Trip.objects.create(
            trip_id='ZUGU-TRIP-900001',
            passenger=self.passenger,
            rider=self.rider,
            status='IN_PROGRESS',
            pickup_location='Kampala',
            pickup_latitude='0.313600',
            pickup_longitude='32.581100',
            destination_location='Ntinda',
            destination_latitude='0.347600',
            destination_longitude='32.610500',
        )
        self.passenger_token = str(RefreshToken.for_user(self.passenger_user).access_token)
        self.rider_token = str(RefreshToken.for_user(self.rider_user).access_token)
        self.other_token = str(RefreshToken.for_user(self.other_user).access_token)

    def communicator(self, user=None, token=None):
        headers = []
        if token is not None:
            headers.append((b'authorization', f'Bearer {token}'.encode()))
        elif user is not None:
            tokens = {
                self.passenger_user.pk: self.passenger_token,
                self.rider_user.pk: self.rider_token,
                self.other_user.pk: self.other_token,
            }
            access_token = tokens[user.pk]
            headers.append((b'authorization', f'Bearer {access_token}'.encode()))
        return WebsocketCommunicator(
            application,
            f'/ws/trips/{self.trip.trip_id}/tracking/',
            headers=headers,
        )

    def test_jwt_participants_connect_and_rider_broadcasts_persisted_location(self):
        async def run():
            rider_socket = self.communicator(self.rider_user)
            passenger_socket = self.communicator(self.passenger_user)
            rider_connected, _ = await rider_socket.connect()
            passenger_connected, _ = await passenger_socket.connect()
            self.assertTrue(rider_connected)
            self.assertTrue(passenger_connected)

            await rider_socket.send_json_to({
                'type': 'location_update',
                'latitude': 1.4300,
                'longitude': 31.3500,
                'accuracy': 8.5,
                'speed': 25.0,
            })
            rider_update = await rider_socket.receive_json_from(timeout=1)
            passenger_update = await passenger_socket.receive_json_from(timeout=1)
            self.assertEqual(rider_update['type'], 'rider_location')
            self.assertEqual(passenger_update['type'], 'rider_location')
            self.assertEqual(passenger_update['trip_id'], self.trip.trip_id)
            await rider_socket.disconnect()
            await passenger_socket.disconnect()

        async_to_sync(run)()
        self.assertEqual(self.trip.locations.count(), 1)
        location = self.trip.locations.get()
        self.assertEqual(str(location.latitude), '1.430000')
        self.assertEqual(str(location.longitude), '31.350000')

    def test_rejects_missing_invalid_and_nonparticipant_connections(self):
        async def run():
            missing_token = self.communicator()
            connected, _ = await missing_token.connect()
            self.assertFalse(connected)

            invalid_token = self.communicator(token='not-a-valid-jwt')
            connected, _ = await invalid_token.connect()
            self.assertFalse(connected)

            unrelated = self.communicator(self.other_user)
            connected, _ = await unrelated.connect()
            self.assertFalse(connected)

            missing_trip = WebsocketCommunicator(
                application,
                '/ws/trips/NO-SUCH-TRIP/tracking/',
                headers=[(
                    b'authorization',
                    f'Bearer {self.passenger_token}'.encode(),
                )],
            )
            connected, _ = await missing_trip.connect()
            self.assertFalse(connected)

        async_to_sync(run)()

    def test_passenger_can_broadcast_location_to_rider_and_invalid_gps_is_rejected(self):
        async def run():
            passenger_socket = self.communicator(self.passenger_user)
            connected, _ = await passenger_socket.connect()
            self.assertTrue(connected)
            await passenger_socket.send_json_to({
                'type': 'location_update',
                'latitude': 1,
                'longitude': 32,
            })
            passenger_update = await passenger_socket.receive_json_from(timeout=1)
            self.assertEqual(passenger_update['type'], 'passenger_location')
            passenger_latitude = await self.trip.locations.filter(
                source='PASSENGER',
            ).values_list('latitude', flat=True).afirst()
            self.assertEqual(str(passenger_latitude), '1.000000')

            rider_socket = self.communicator(self.rider_user)
            rider_connected, _ = await rider_socket.connect()
            self.assertTrue(rider_connected)
            initial_passenger_location = await rider_socket.receive_json_from(timeout=1)
            self.assertEqual(initial_passenger_location['type'], 'passenger_location')
            await passenger_socket.disconnect()
            await rider_socket.disconnect()

            rider_socket = self.communicator(self.rider_user)
            connected, _ = await rider_socket.connect()
            self.assertTrue(connected)
            initial_passenger_location = await rider_socket.receive_json_from(timeout=1)
            self.assertEqual(initial_passenger_location['type'], 'passenger_location')
            await rider_socket.send_json_to({
                'type': 'location_update',
                'latitude': 91,
                'longitude': 32,
            })
            error = await rider_socket.receive_json_from(timeout=1)
            self.assertEqual(error['type'], 'error')
            await rider_socket.disconnect()

        async_to_sync(run)()
        self.assertEqual(self.trip.locations.filter(source='PASSENGER').count(), 1)
        self.assertEqual(self.trip.locations.filter(source='RIDER').count(), 0)

    def test_disconnect_reconnect_and_closed_trip_rejected(self):
        async def run():
            socket = self.communicator(self.passenger_user)
            connected, _ = await socket.connect()
            self.assertTrue(connected)
            await socket.disconnect()
            reconnect = self.communicator(self.passenger_user)
            connected, _ = await reconnect.connect()
            self.assertTrue(connected)
            await reconnect.disconnect()

        async_to_sync(run)()
        self.trip.status = 'COMPLETED'
        self.trip.save(update_fields=['status'])

        async def closed_trip():
            socket = self.communicator(self.passenger_user)
            connected, _ = await socket.connect()
            self.assertFalse(connected)

        async_to_sync(closed_trip)()

    def test_gps_frequency_limit_and_timestamp_validation(self):
        async def run():
            socket = self.communicator(self.rider_user)
            connected, _ = await socket.connect()
            self.assertTrue(connected)
            location = {
                'type': 'location_update',
                'latitude': 1.43,
                'longitude': 31.35,
                'accuracy': 8.5,
                'speed': 25.0,
            }
            await socket.send_json_to(location)
            self.assertEqual((await socket.receive_json_from(timeout=1))['type'], 'rider_location')

            await socket.send_json_to({**location, 'latitude': 1.44})
            error = await socket.receive_json_from(timeout=1)
            self.assertEqual(error['type'], 'error')
            self.assertIn('frequent', error['message'])
            await socket.disconnect()

        async_to_sync(run)()
        self.assertEqual(self.trip.locations.count(), 1)
