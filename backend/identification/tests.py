from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from notifications.models import Notification
from passengers.models import PassengerProfile, PassengerVerification
from riders.models import Motorcycle, RiderProfile, Verification
from trips.models import Trip

from .models import IdentificationLog, IdentificationProfile, QRReference, TripIdentityVerification

User = get_user_model()


class IdentificationApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(
            username='identification_admin',
            password='StrongPass123!',
            role='ADMIN',
            is_staff=True,
        )
        self.passenger_user = User.objects.create_user(
            username='identification_passenger',
            password='StrongPass123!',
            role='PASSENGER',
            phone_number='256700001101',
        )
        self.rider_user = User.objects.create_user(
            username='identification_rider',
            password='StrongPass123!',
            role='RIDER',
            phone_number='256700001102',
        )
        self.other_rider_user = User.objects.create_user(
            username='identification_other_rider',
            password='StrongPass123!',
            role='RIDER',
        )
        self.passenger = PassengerProfile.objects.create(
            user=self.passenger_user,
            passenger_id='ZUGU-P-IDENTIFICATION',
            address='Private passenger address',
            district='Kampala',
        )
        self.rider = RiderProfile.objects.create(
            user=self.rider_user,
            national_id='PRIVATE-RIDER-NATIONAL-ID',
            address='Private rider address',
            district='Kampala',
            status='VERIFIED',
            account_status='ACTIVE',
        )
        self.other_rider = RiderProfile.objects.create(
            user=self.other_rider_user,
            national_id='PRIVATE-OTHER-RIDER-ID',
            status='VERIFIED',
        )
        self.rider_verification = Verification.objects.create(
            rider=self.rider,
            verified_by=self.admin,
            decision='APPROVED',
        )
        self.other_rider_verification = Verification.objects.create(
            rider=self.other_rider,
            verified_by=self.admin,
            decision='APPROVED',
        )
        self.rider_user.is_verified = True
        self.rider_user.save(update_fields=['is_verified'])
        self.other_rider_user.is_verified = True
        self.other_rider_user.save(update_fields=['is_verified'])
        self.motorcycle = Motorcycle.objects.create(
            rider=self.rider,
            registration_number='UAB 123X',
            make='Bajaj',
            model='Boxer',
            color='Black',
            ownership_type='OWNED',
            is_primary=True,
            is_verified=True,
        )
        self.trip = Trip.objects.create(
            trip_id='ZUGU-TRIP-IDENTITY-1',
            passenger=self.passenger,
            rider=self.rider,
            motorcycle=self.motorcycle,
            pickup_location='Kampala',
            pickup_latitude='0.313600',
            pickup_longitude='32.581100',
            destination_location='Ntinda',
            destination_latitude='0.347600',
            destination_longitude='32.610500',
            status='ACCEPTED',
        )
        self.passenger_identification = IdentificationProfile.objects.get(user=self.passenger_user)
        self.rider_identification = IdentificationProfile.objects.get(user=self.rider_user)
        self.other_rider_identification = IdentificationProfile.objects.get(user=self.other_rider_user)
        self.passenger_reference = self.active_reference(self.passenger_identification)
        self.rider_reference = self.active_reference(self.rider_identification)
        self.other_rider_reference = self.active_reference(self.other_rider_identification)

    def active_reference(self, identification):
        return QRReference.objects.get(identification=identification, is_active=True).reference

    def verify_endpoint(self, reference):
        return self.client.post(
            '/api/identification/verify/',
            {'secure_reference': reference},
            format='json',
        )

    def test_profile_generation_and_private_qr_image(self):
        self.assertTrue(self.rider_identification.identification_number.startswith('ZUG-RID-'))
        self.assertTrue(self.passenger_identification.identification_number.startswith('ZUG-PAS-'))
        self.assertNotEqual(
            self.rider_identification.identification_number,
            self.passenger_identification.identification_number,
        )
        self.client.force_authenticate(self.rider_user)
        response = self.client.get('/api/identification/me/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['identification_number'], self.rider_identification.identification_number)
        response = self.client.get('/api/identification/me/qr/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        self.assertTrue(response.content.startswith(b'\x89PNG'))

    def test_verified_public_rider_verification_is_privacy_limited(self):
        response = self.client.get(
            f'/api/identification/public/verify/{self.rider_reference}/',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(data['outcome'], 'VALID_AND_VERIFIED')
        self.assertEqual(data['identity']['identification_number'], self.rider_identification.identification_number)
        self.assertFalse(data['identity']['is_eligible'])
        self.assertTrue(data['identity']['identity_match'])
        self.assertEqual(data['identity']['motorcycle']['registration_number'], 'UAB 123X')
        self.assertNotIn('national_id', str(response.data))
        self.assertNotIn('phone_number', str(response.data))
        self.assertNotIn('address', str(response.data))
        self.assertNotIn('PRIVATE-RIDER-NATIONAL-ID', str(response.data))
        Trip.objects.filter(pk=self.trip.pk).update(status='COMPLETED')
        response = self.client.get(
            f'/api/identification/public/verify/{self.rider_reference}/',
        )
        self.assertTrue(response.data['data']['identity']['is_eligible'])

    def test_pending_passenger_and_unverified_motorcycle_states(self):
        self.client.force_authenticate(self.admin)
        response = self.verify_endpoint(self.passenger_reference)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['outcome'], 'VALID_BUT_PENDING')
        PassengerVerification.objects.create(
            passenger=self.passenger,
            status='VERIFIED',
            reviewed_by=self.admin,
            reviewed_at=timezone.now(),
        )
        self.passenger_user.is_verified = True
        self.passenger_user.save(update_fields=['is_verified'])
        Motorcycle.objects.filter(pk=self.motorcycle.pk).update(is_verified=False)
        response = self.client.get(
            f'/api/identification/public/verify/{self.rider_reference}/',
        )
        self.assertFalse(response.data['data']['identity']['is_eligible'])
        self.assertIsNone(response.data['data']['identity']['motorcycle'])
        self.assertEqual(response.data['data']['identity']['motorcycle_verification_status'], 'UNVERIFIED')
        response = self.client.get(
            f'/api/identification/public/verify/{self.passenger_reference}/',
        )
        self.assertEqual(response.data['data']['outcome'], 'VALID_AND_VERIFIED')

    def test_suspended_inactive_invalid_and_revoked_references(self):
        self.rider.account_status = 'SUSPENDED'
        self.rider.save(update_fields=['account_status'])
        response = self.client.get(
            f'/api/identification/public/verify/{self.rider_reference}/',
        )
        self.assertEqual(response.data['data']['outcome'], 'SUSPENDED')
        self.rider.account_status = 'ACTIVE'
        self.rider.save(update_fields=['account_status'])

        self.client.force_authenticate(self.rider_user)
        response = self.client.post('/api/identification/me/qr/revoke/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['data']['qr_active'])
        response = self.client.get(
            f'/api/identification/public/verify/{self.rider_reference}/',
        )
        self.assertEqual(response.data['data']['outcome'], 'REVOKED_QR')
        response = self.client.get('/api/identification/public/verify/invalid-token/')
        self.assertEqual(response.data['data']['outcome'], 'INVALID_QR')
        self.assertTrue(IdentificationLog.objects.filter(outcome='REVOKED_QR').exists())
        self.assertTrue(IdentificationLog.objects.filter(outcome='INVALID_QR').exists())

    def test_verified_profile_without_approval_record_is_not_verified(self):
        self.rider.verifications.all().delete()
        response = self.client.get(
            f'/api/identification/public/verify/{self.rider_reference}/',
        )
        self.assertEqual(response.data['data']['outcome'], 'VALID_BUT_UNVERIFIED')
        self.assertEqual(
            response.data['data']['identity']['verification_status'],
            'PENDING',
        )
        self.assertFalse(response.data['data']['identity']['is_eligible'])

    def test_qr_rotation_invalidates_previous_token_and_notifies_owner(self):
        old_reference = self.rider_reference
        self.client.force_authenticate(self.rider_user)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/api/identification/me/qr/regenerate/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        new_reference = self.active_reference(self.rider_identification)
        self.assertNotEqual(old_reference, new_reference)
        old = QRReference.objects.get(reference=old_reference)
        self.assertFalse(old.is_active)
        self.assertIsNotNone(old.revoked_at)
        result = self.client.get(f'/api/identification/public/verify/{old_reference}/')
        self.assertEqual(result.data['data']['outcome'], 'REVOKED_QR')
        self.assertTrue(Notification.objects.filter(
            recipient=self.rider_user,
            notification_type='IDENTIFICATION_QR_UPDATED',
        ).exists())

    def test_users_cannot_access_another_users_qr_and_admin_is_restricted(self):
        self.client.force_authenticate(self.passenger_user)
        response = self.client.get('/api/identification/me/')
        self.assertEqual(response.data['data']['identification_number'], self.passenger_identification.identification_number)
        self.assertNotEqual(response.data['data']['identification_number'], self.rider_identification.identification_number)
        response = self.client.post('/api/identification/me/qr/revoke/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(QRReference.objects.get(
            identification=self.rider_identification, is_active=True,
        ))
        self.assertEqual(self.client.get('/api/identification/admin/').status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.admin)
        response = self.client.get('/api/identification/admin/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn(self.rider_reference, str(response.data))

    def test_trip_participants_can_confirm_each_other_without_starting_trip(self):
        self.client.force_authenticate(self.passenger_user)
        response = self.client.post(
            f'/api/identification/trips/{self.trip.trip_id}/verify-rider/',
            {'secure_reference': self.rider_reference},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['data']['verification_result'], 'MATCH')
        self.assertTrue(response.data['data']['identity_matches'])
        self.trip.refresh_from_db()
        self.assertEqual(self.trip.status, 'ACCEPTED')
        self.assertFalse(self.trip.pin_verified)

        self.client.force_authenticate(self.rider_user)
        response = self.client.post(
            f'/api/identification/trips/{self.trip.trip_id}/verify-passenger/',
            {'secure_reference': self.passenger_reference},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['data']['verification_result'], 'VALID_BUT_PENDING')
        response = self.client.get(
            f'/api/identification/trips/{self.trip.trip_id}/verification-status/',
        )
        self.assertTrue(response.data['data']['passenger_confirmation']['confirmed'])
        self.assertFalse(response.data['data']['rider_confirmation']['confirmed'])

    def test_trip_mismatch_is_audited_and_notified(self):
        self.client.force_authenticate(self.passenger_user)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                f'/api/identification/trips/{self.trip.trip_id}/verify-rider/',
                {'secure_reference': self.other_rider_reference},
                format='json',
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['data']['verification_result'], 'MISMATCH')
        self.assertFalse(response.data['data']['identity_matches'])
        self.assertTrue(IdentificationLog.objects.filter(
            associated_trip=self.trip,
            outcome='MISMATCH',
        ).exists())
        self.assertTrue(Notification.objects.filter(
            recipient=self.passenger_user,
            notification_type='IDENTITY_MISMATCH',
        ).exists())

    def test_nonparticipant_cannot_confirm_or_read_trip_identity(self):
        self.client.force_authenticate(self.other_rider_user)
        response = self.client.post(
            f'/api/identification/trips/{self.trip.trip_id}/verify-rider/',
            {'secure_reference': self.rider_reference},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f'/api/identification/trips/{self.trip.trip_id}/identity-history/').status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_duplicate_successful_trip_confirmation_is_idempotent(self):
        self.client.force_authenticate(self.passenger_user)
        url = f'/api/identification/trips/{self.trip.trip_id}/verify-rider/'
        first = self.client.post(url, {'secure_reference': self.rider_reference}, format='json')
        second = self.client.post(url, {'secure_reference': self.rider_reference}, format='json')
        self.assertEqual(first.data['data']['timestamp'], second.data['data']['timestamp'])
        self.assertEqual(
            TripIdentityVerification.objects.filter(
                trip=self.trip,
                verified_user=self.passenger_user,
                verification_result='MATCH',
            ).count(),
            1,
        )

    def test_qr_notification_failure_does_not_break_revocation(self):
        self.client.force_authenticate(self.rider_user)
        with self.captureOnCommitCallbacks(execute=True), patch(
            'notifications.services.notification_service.schedule_notification',
            side_effect=RuntimeError('notification unavailable'),
        ), patch('identification.services.logger.exception'):
            response = self.client.post('/api/identification/me/qr/revoke/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(QRReference.objects.filter(
            identification=self.rider_identification,
            is_active=True,
        ).exists())

    @patch('identification.views.PublicVerificationThrottle.rate', '1/hour')
    def test_public_verification_throttle_is_applied(self):
        first = self.client.get(f'/api/identification/public/verify/{self.rider_reference}/')
        second = self.client.get(f'/api/identification/public/verify/{self.rider_reference}/')
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
