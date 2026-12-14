from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    PassengerProfile,
    PassengerEmergencyContact,
    PassengerDocument,
)


User = get_user_model()


class PassengerModuleTests(APITestCase):
    def setUp(self):
        self.passenger = User.objects.create_user(
            username='passenger',
            password='StrongPass123!',
            role='PASSENGER',
            phone_number='+256700000001',
        )
        self.rider = User.objects.create_user(
            username='rider',
            password='StrongPass123!',
            role='RIDER',
        )
        self.admin = User.objects.create_user(
            username='admin',
            password='StrongPass123!',
            role='ADMIN',
            is_staff=True,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user)

    def create_profile(self):
        self.authenticate(self.passenger)
        response = self.client.post('/api/passengers/profile/create/', {
            'district': 'Kampala',
            'address': 'Wandegeya',
            'date_of_birth': '1995-01-01',
            'gender': 'FEMALE',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return PassengerProfile.objects.get(user=self.passenger)

    def test_profile_create_retrieve_update_and_duplicate_prevention(self):
        profile = self.create_profile()
        self.assertTrue(profile.passenger_id.startswith('ZUGU-P-'))
        response = self.client.get('/api/passengers/me/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.patch('/api/passengers/me/update/', {'bio': 'Safe traveller'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response = self.client.post('/api/passengers/profile/create/', {'district': 'Mukono'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_passenger_profile_returns_not_found(self):
        self.authenticate(self.passenger)

        response = self.client.get('/api/passengers/me/')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['detail'], 'Passenger profile not found.')

    def test_rider_cannot_create_passenger_profile(self):
        self.authenticate(self.rider)
        response = self.client.post('/api/passengers/profile/create/', {'district': 'Kampala'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_emergency_contact_primary_and_owner_restrictions(self):
        profile = self.create_profile()
        response = self.client.post('/api/passengers/emergency-contacts/', {
            'full_name': 'Jane Doe',
            'relationship': 'Sister',
            'phone_number': '+256700000002',
            'is_primary': False,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        first = PassengerEmergencyContact.objects.get(passenger=profile)
        self.assertTrue(first.is_primary)
        response = self.client.post('/api/passengers/emergency-contacts/', {
            'full_name': 'John Doe',
            'relationship': 'Friend',
            'phone_number': '+256700000003',
            'is_primary': True,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        first.refresh_from_db()
        self.assertFalse(first.is_primary)

        other = User.objects.create_user(username='other', password='StrongPass123!', role='PASSENGER')
        self.authenticate(other)
        response = self.client.get(f'/api/passengers/emergency-contacts/{first.pk}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_document_upload_validation_and_pending_delete(self):
        profile = self.create_profile()
        invalid = SimpleUploadedFile('file.exe', b'invalid', content_type='application/octet-stream')
        response = self.client.post('/api/passengers/verification/documents/', {
            'document_type': 'NATIONAL_ID',
            'document_file': invalid,
        }, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        valid = SimpleUploadedFile('id.pdf', b'%PDF-1.4', content_type='application/pdf')
        response = self.client.post('/api/passengers/verification/documents/', {
            'document_type': 'NATIONAL_ID',
            'document_file': valid,
        }, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        document = PassengerDocument.objects.get(passenger=profile)
        response = self.client.delete(f'/api/passengers/verification/documents/{document.pk}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_admin_document_decision_and_verification_approval(self):
        profile = self.create_profile()
        document = PassengerDocument.objects.create(
            passenger=profile,
            document_type='NATIONAL_ID',
            document_file=SimpleUploadedFile('id.pdf', b'%PDF-1.4', content_type='application/pdf'),
        )
        self.authenticate(self.admin)
        response = self.client.post(f'/api/passengers/admin/documents/{document.pk}/approve/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        document.refresh_from_db()
        self.assertEqual(document.status, 'APPROVED')
        response = self.client.post(f'/api/passengers/admin/verifications/{profile.pk}/approve/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertTrue(profile.user.is_verified)

    def test_passenger_cannot_administer_verification_or_account_status(self):
        profile = self.create_profile()
        self.authenticate(self.passenger)
        response = self.client.post(f'/api/passengers/admin/verifications/{profile.pk}/approve/')
        self.assertIn(response.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))
        response = self.client.post(f'/api/passengers/admin/{profile.pk}/suspend/', {'reason': 'Self'}, format='json')
        self.assertIn(response.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

    def test_admin_account_suspend_reinstate_and_record(self):
        profile = self.create_profile()
        self.authenticate(self.admin)
        response = self.client.post(f'/api/passengers/admin/{profile.pk}/suspend/', {'reason': 'Safety investigation'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertEqual(profile.account_status, 'SUSPENDED')
        response = self.client.post(f'/api/passengers/admin/{profile.pk}/reinstate/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertEqual(profile.account_status, 'ACTIVE')

    def test_dashboard_public_lookup_and_private_information(self):
        profile = self.create_profile()
        self.authenticate(self.passenger)
        response = self.client.get('/api/passengers/dashboard/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.logout()
        response = self.client.get(f'/api/passengers/public/{profile.passenger_id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        serialized = str(response.data)
        self.assertNotIn('address', serialized)
        self.assertNotIn('phone_number', serialized)
        self.assertNotIn('document', serialized)
