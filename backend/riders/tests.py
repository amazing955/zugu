from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase
from rest_framework import status

from .models import RiderProfile, Motorcycle, RiderDocument


User = get_user_model()


class RiderModuleTests(APITestCase):
    def setUp(self):
        self.rider = User.objects.create_user(username='rider', password='StrongPass123!', role='RIDER')
        self.passenger = User.objects.create_user(username='passenger', password='StrongPass123!', role='PASSENGER')
        self.admin = User.objects.create_user(username='admin', password='StrongPass123!', role='ADMIN', is_staff=True)
        self.profile = RiderProfile.objects.create(
            user=self.rider,
            national_id='CM123456',
            date_of_birth='1995-01-01',
            address='Kampala',
            district='Kampala',
        )
        self.motorcycle = Motorcycle.objects.create(
            rider=self.profile,
            registration_number='UAB123A',
            make='Honda',
            model='Ace',
            ownership_type='OWNED',
            is_primary=True,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user)

    def test_rider_profile_is_owner_only(self):
        self.authenticate(self.rider)
        response = self.client.get('/api/riders/me/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.authenticate(self.passenger)
        response = self.client.get('/api/riders/me/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_motorcycle_create_list_and_primary(self):
        self.authenticate(self.rider)
        response = self.client.post('/api/riders/motorcycles/', {
            'registration_number': 'UAB456B',
            'make': 'Yamaha',
            'model': 'Saluto',
            'ownership_type': 'LEASED',
            'is_primary': True,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.motorcycle.refresh_from_db()
        self.assertFalse(self.motorcycle.is_primary)

        second = Motorcycle.objects.get(registration_number='UAB456B')
        response = self.client.patch(f'/api/riders/motorcycles/{second.pk}/primary/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Motorcycle.objects.get(pk=second.pk).is_primary)

    def test_motorcycle_duplicate_registration_rejected(self):
        self.authenticate(self.rider)
        response = self.client.post('/api/riders/motorcycles/', {
            'registration_number': 'uab123a',
            'make': 'Honda',
            'ownership_type': 'OWNED',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_document_upload_validation_and_private_access(self):
        self.authenticate(self.rider)
        invalid = SimpleUploadedFile('bad.exe', b'bad', content_type='application/octet-stream')
        response = self.client.post('/api/riders/documents/', {
            'document_type': 'NATIONAL_ID',
            'document_number': 'CM123456',
            'document_file': invalid,
        }, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        valid = SimpleUploadedFile('permit.pdf', b'%PDF-1.4', content_type='application/pdf')
        response = self.client.post('/api/riders/documents/', {
            'document_type': 'DRIVING_PERMIT',
            'document_number': 'DP123',
            'document_file': valid,
        }, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        document = RiderDocument.objects.get(pk=response.data['data']['id'])
        self.authenticate(self.passenger)
        response = self.client.get(f'/api/riders/documents/{document.pk}/file/')
        self.assertIn(response.status_code, (status.HTTP_404_NOT_FOUND, status.HTTP_403_FORBIDDEN))

    def test_admin_document_and_rider_decisions(self):
        document = RiderDocument.objects.create(
            rider=self.profile,
            document_type='NATIONAL_ID',
            document_number='CM123456',
            document_file=SimpleUploadedFile('id.pdf', b'%PDF-1.4', content_type='application/pdf'),
        )
        self.authenticate(self.rider)
        response = self.client.post('/api/riders/verification/submit/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.authenticate(self.admin)
        response = self.client.post(f'/api/admin/rider-documents/{document.pk}/approve/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        document.refresh_from_db()
        self.assertEqual(document.status, 'APPROVED')

    def test_public_identification_hides_private_fields(self):
        self.profile.status = 'VERIFIED'
        self.profile.account_status = 'ACTIVE'
        self.profile.zugu_id = 'ZUGU-RD-000001'
        self.profile.save()
        self.authenticate(self.passenger)
        response = self.client.get('/api/riders/public/ZUGU-RD-000001/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        serialized = str(response.data)
        self.assertNotIn('CM123456', serialized)
        self.assertNotIn('password', serialized)

    def test_suspension_and_reinstatement_require_admin(self):
        self.authenticate(self.rider)
        response = self.client.post(f'/api/admin/riders/{self.profile.pk}/suspend/', {'reason': 'Safety review'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.authenticate(self.admin)
        response = self.client.post(f'/api/admin/riders/{self.profile.pk}/suspend/', {'reason': 'Safety review'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.account_status, 'SUSPENDED')
        response = self.client.post(f'/api/admin/riders/{self.profile.pk}/reinstate/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
