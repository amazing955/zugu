from asgiref.sync import async_to_sync
from celery.exceptions import Retry
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TestCase, TransactionTestCase, override_settings
from unittest.mock import patch
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from config.asgi import application
from .models import (
    DeviceToken,
    Notification,
    NotificationDelivery,
    NotificationPreference,
)
from .services.notification_service import create_notification
from .services.push_service import send_push_notification
from .services.tasks import deliver_push_notification
from passengers.models import PassengerProfile, PassengerDocument
from passengers.services.verification_service import approve_passenger, reject_passenger
from riders.models import Motorcycle, RiderProfile, RiderDocument
from riders.services import approve_rider, reject_rider

User = get_user_model()


class NotificationApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='notice_user', password='StrongPass123!', role='PASSENGER')
        self.other = User.objects.create_user(username='notice_other', password='StrongPass123!', role='RIDER')
        self.admin = User.objects.create_user(
            username='notice_admin', password='StrongPass123!', role='ADMIN', is_staff=True
        )
        self.client.force_authenticate(self.user)

    def create_notification(self, **kwargs):
        defaults = {
            'recipient': self.user,
            'title': 'Trip accepted',
            'message': 'Your trip was accepted.',
            'notification_type': 'TRIP_ACCEPTED',
        }
        defaults.update(kwargs)
        return create_notification(**defaults)

    def test_list_filter_pagination_unread_and_read_all(self):
        for index in range(23):
            self.create_notification(
                title=f'Notification {index}',
                deduplication_key=f'list:{index}',
            )
        response = self.client.get('/api/notifications/?is_read=false&page_size=5')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['data']), 5)
        self.assertEqual(response.data['pagination']['count'], 23)
        unread = self.client.get('/api/notifications/unread-count/')
        self.assertEqual(unread.data['data']['unread_count'], 23)
        response = self.client.post('/api/notifications/read-all/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['updated_count'], 23)

    def test_private_notification_owner_read_archive(self):
        notification = self.create_notification(deduplication_key='private:one')
        self.client.force_authenticate(self.other)
        response = self.client.get(f'/api/notifications/{notification.pk}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(self.user)
        response = self.client.patch(f'/api/notifications/{notification.pk}/read/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.patch(f'/api/notifications/{notification.pk}/archive/')
        self.assertTrue(response.data['data']['is_archived'])

    def test_preferences_respected_but_critical_safety_persists(self):
        preferences = NotificationPreference.objects.get(user=self.user)
        preferences.in_app_enabled = False
        preferences.trip_updates_enabled = False
        preferences.safety_alerts_enabled = False
        preferences.save()
        suppressed = self.create_notification(
            notification_type='TRIP_ACCEPTED',
            deduplication_key='pref:suppressed',
        )
        self.assertIsNone(suppressed)
        mandatory = self.create_notification(
            notification_type='SAFETY_ALERT',
            priority='CRITICAL',
            deduplication_key='pref:critical',
        )
        self.assertIsNotNone(mandatory)
        self.assertTrue(mandatory.deliveries.filter(channel='IN_APP').exists())

    def test_device_token_not_exposed_and_owner_enforced(self):
        response = self.client.post('/api/notifications/devices/', {
            'device_token': 'private-fcm-token-1',
            'platform': 'ANDROID',
            'device_name': 'Test phone',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn('device_token', response.data['data'])
        device_id = response.data['data']['id']
        self.client.force_authenticate(self.other)
        response = self.client.delete(f'/api/notifications/devices/{device_id}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        response = self.client.post('/api/notifications/devices/', {
            'device_token': 'private-fcm-token-1',
            'platform': 'ANDROID',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        response = self.client.patch(f'/api/notifications/devices/{device_id}/', {
            'device_token': 'private-fcm-token-2',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_device_owner_can_update_token_without_exposing_it(self):
        response = self.client.post('/api/notifications/devices/', {
            'device_token': 'private-fcm-token-old',
            'platform': 'ANDROID',
        }, format='json')
        device_id = response.data['data']['id']
        response = self.client.patch(f'/api/notifications/devices/{device_id}/', {
            'device_token': 'private-fcm-token-new',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn('device_token', response.data['data'])
        self.assertEqual(DeviceToken.objects.get(pk=device_id).device_token, 'private-fcm-token-new')

    def test_admin_announcements_require_staff_and_scope(self):
        self.client.force_authenticate(self.user)
        response = self.client.post('/api/notifications/admin/announcements/', {
            'title': 'Notice',
            'message': 'Service update.',
            'audience': 'ALL',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_verification_decisions_create_private_notifications(self):
        passenger_profile = PassengerProfile.objects.create(
            user=self.user,
            passenger_id='ZUGU-P-NOTICE-1',
        )
        PassengerDocument.objects.create(
            passenger=passenger_profile,
            document_type='NATIONAL_ID',
            document_file='passenger-id.pdf',
            status='APPROVED',
        )
        with self.captureOnCommitCallbacks(execute=True):
            approve_passenger(passenger_profile, self.admin)
        self.assertTrue(Notification.objects.filter(
            recipient=self.user,
            notification_type='VERIFICATION_APPROVED',
        ).exists())

        rider_user = User.objects.create_user(username='notice_rider', password='StrongPass123!', role='RIDER')
        rider_profile = RiderProfile.objects.create(
            user=rider_user,
            national_id='NOTICE-RIDER-NID',
            address='Kampala',
            district='Kampala',
            date_of_birth='1990-01-01',
        )
        for document_type in ('NATIONAL_ID', 'DRIVING_PERMIT', 'MOTORCYCLE_LOGBOOK'):
            RiderDocument.objects.create(
                rider=rider_profile,
                document_type=document_type,
                document_file=f'{document_type.lower()}.pdf',
                status='APPROVED',
            )
        Motorcycle.objects.create(
            rider=rider_profile,
            registration_number='UFX-123A',
            make='Bajaj',
            ownership_type='OWNED',
        )
        with self.captureOnCommitCallbacks(execute=True):
            approve_rider(rider_profile, self.admin)
        self.assertTrue(Notification.objects.filter(
            recipient=rider_user,
            notification_type='VERIFICATION_APPROVED',
        ).exists())

        with self.captureOnCommitCallbacks(execute=True):
            reject_passenger(passenger_profile, self.admin, 'Please resubmit your document.')
            reject_rider(rider_profile, self.admin, 'Please review your submission.')
        self.assertEqual(Notification.objects.filter(
            recipient__in=[self.user, rider_user],
            notification_type='VERIFICATION_REJECTED',
        ).count(), 2)
        self.client.force_authenticate(self.admin)
        response = self.client.post('/api/notifications/admin/announcements/', {
            'title': 'Notice',
            'message': 'Service update.',
            'audience': 'ALL',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(FIREBASE_ENABLED=False)
    def test_missing_firebase_does_not_break_notification(self):
        notification = self.create_notification(deduplication_key='firebase:off')
        result = send_push_notification(notification)
        self.assertFalse(result)
        self.assertEqual(
            notification.deliveries.get(channel='PUSH').status,
            'FAILED',
        )

    def test_push_success_and_invalid_token_deactivation(self):
        device = DeviceToken.objects.create(
            user=self.user,
            device_token='fcm-token-success',
            platform='ANDROID',
        )
        notification = self.create_notification(deduplication_key='firebase:success')
        with patch('notifications.services.push_service._firebase_app', return_value=object()), \
                patch('firebase_admin.messaging.send', return_value='message-id'):
            self.assertTrue(send_push_notification(notification))
        self.assertEqual(notification.deliveries.get(channel='PUSH').status, 'SENT')
        device.refresh_from_db()
        self.assertIsNotNone(device.last_used_at)

        invalid_device = DeviceToken.objects.create(
            user=self.other,
            device_token='fcm-token-invalid',
            platform='IOS',
        )
        invalid_notification = create_notification(
            recipient=self.other,
            title='Invalid token test',
            message='Test message.',
            deduplication_key='firebase:invalid',
        )
        from firebase_admin import messaging
        with patch('notifications.services.push_service._firebase_app', return_value=object()), \
                patch(
                    'firebase_admin.messaging.send',
                    side_effect=messaging.UnregisteredError('unregistered'),
                ):
            self.assertFalse(send_push_notification(invalid_notification))
        invalid_device.refresh_from_db()
        self.assertFalse(invalid_device.is_active)


class NotificationCeleryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='celery_notice_user',
            password='StrongPass123!',
            role='PASSENGER',
        )

    @override_settings(FIREBASE_ENABLED=True)
    def test_broker_failure_preserves_in_app_and_websocket_delivery(self):
        with patch(
            'notifications.services.tasks.deliver_push_notification.delay',
            side_effect=RuntimeError('broker unavailable'),
        ), self.captureOnCommitCallbacks(execute=True):
            notification = create_notification(
                recipient=self.user,
                title='Trip accepted',
                message='Your rider accepted.',
                notification_type='TRIP_ACCEPTED',
                deduplication_key='celery:broker-failure',
            )

        self.assertEqual(notification.deliveries.get(channel='IN_APP').status, 'SENT')
        self.assertEqual(notification.deliveries.get(channel='WEBSOCKET').status, 'SENT')
        self.assertEqual(notification.deliveries.get(channel='PUSH').status, 'FAILED')

    @override_settings(FIREBASE_ENABLED=True)
    def test_push_task_is_queued_only_after_commit_and_deduplicated(self):
        with patch('notifications.services.tasks.deliver_push_notification.delay') as enqueue:
            with self.captureOnCommitCallbacks(execute=True) as callbacks:
                notification = create_notification(
                    recipient=self.user,
                    title='Trip accepted',
                    message='Your rider accepted.',
                    notification_type='TRIP_ACCEPTED',
                    deduplication_key='celery:after-commit',
                )
                self.assertFalse(enqueue.called)
                duplicate = create_notification(
                    recipient=self.user,
                    title='Duplicate',
                    message='Should not dispatch twice.',
                    notification_type='TRIP_ACCEPTED',
                    deduplication_key='celery:after-commit',
                )
                self.assertEqual(duplicate.pk, notification.pk)

            self.assertEqual(enqueue.call_count, 1)
            enqueue.assert_called_once_with(notification.pk)
            self.assertEqual(len(callbacks), 2)
            self.assertEqual(
                notification.deliveries.get(channel='PUSH').status,
                'PENDING',
            )

    def test_push_task_retries_temporary_failure_and_skips_already_sent_delivery(self):
        notification = create_notification(
            recipient=self.user,
            title='Trip accepted',
            message='Your rider accepted.',
            notification_type='TRIP_ACCEPTED',
            deduplication_key='celery:retry',
        )
        with patch(
            'notifications.services.push_service.send_push_notification',
            side_effect=RuntimeError('temporary provider failure'),
        ) as send:
            with patch.object(deliver_push_notification, 'retry', side_effect=Retry()) as retry:
                with self.assertRaises(Retry):
                    deliver_push_notification.run(notification.pk)
        send.assert_called_once_with(notification)
        self.assertEqual(retry.call_args.kwargs['max_retries'], 3)

        with patch(
            'notifications.services.push_service.send_push_notification',
            return_value=True,
        ) as send:
            result = deliver_push_notification.apply(args=(notification.pk,), throw=True)
        self.assertTrue(result.successful())
        send.assert_called_once_with(notification)

        NotificationDelivery.objects.update_or_create(
            notification=notification,
            channel='PUSH',
            defaults={'status': 'SENT'},
        )
        with patch('notifications.services.push_service.send_push_notification') as send:
            result = deliver_push_notification.apply(args=(notification.pk,), throw=True)
        self.assertTrue(result.successful())
        send.assert_not_called()


class NotificationWebSocketTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.user = User.objects.create_user(username='socket_user', password='StrongPass123!', role='PASSENGER')
        self.other = User.objects.create_user(username='socket_other', password='StrongPass123!', role='PASSENGER')
        self.token = str(RefreshToken.for_user(self.user).access_token)
        self.other_token = str(RefreshToken.for_user(self.other).access_token)

    def communicator(self, token=None):
        headers = []
        if token:
            headers.append((b'authorization', f'Bearer {token}'.encode()))
        return WebsocketCommunicator(
            application,
            '/ws/notifications/',
            headers=headers,
        )

    def test_private_notification_websocket_delivery(self):
        async def run():
            receiver = self.communicator(self.token)
            unrelated = self.communicator(self.other_token)
            receiver_connected, _ = await receiver.connect()
            unrelated_connected, _ = await unrelated.connect()
            self.assertTrue(receiver_connected)
            self.assertTrue(unrelated_connected)

            notification = await database_sync_to_async(create_notification)(
                recipient=self.user,
                title='Trip accepted',
                message='Your rider accepted.',
                notification_type='TRIP_ACCEPTED',
                deduplication_key='socket:one',
            )
            incoming = await receiver.receive_json_from(timeout=2)
            self.assertEqual(incoming['type'], 'notification')
            self.assertEqual(incoming['notification']['id'], notification.pk)
            self.assertTrue(await unrelated.receive_nothing(timeout=0.1))
            await receiver.disconnect()
            await unrelated.disconnect()

        async_to_sync(run)()

    def test_unauthenticated_websocket_rejected(self):
        async def run():
            socket = self.communicator()
            connected, _ = await socket.connect()
            self.assertFalse(connected)

        async_to_sync(run)()
