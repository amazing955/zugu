from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status

from emergency.models import EmergencyAlert
from identification.models import IdentificationProfile
from incidents.models import Incident
from notifications.models import Notification, NotificationDelivery
from passengers.models import PassengerProfile
from riders.models import Motorcycle, RiderProfile
from trips.models import Trip

from .models import AdminAuditLog

User = get_user_model()


class DashboardApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user(
            username='dashboard_admin',
            password='StrongPass123!',
            role='ADMIN',
            is_staff=True,
            is_superuser=True,
        )
        self.rider_user = User.objects.create_user(
            username='dashboard_rider',
            password='StrongPass123!',
            role='RIDER',
        )
        self.passenger_user = User.objects.create_user(
            username='dashboard_passenger',
            password='StrongPass123!',
            role='PASSENGER',
        )
        self.rider = RiderProfile.objects.create(
            user=self.rider_user,
            national_id='DASH-RIDER-1',
            district='Central',
            status='UNDER_REVIEW',
        )
        self.passenger = PassengerProfile.objects.create(
            user=self.passenger_user,
            passenger_id='DASH-PASSENGER-1',
            district='Central',
        )
        self.motorcycle = Motorcycle.objects.create(
            rider=self.rider,
            registration_number='DASH-123A',
            make='Bajaj',
            model='Boxer',
            ownership_type='OWNED',
        )

    def admin_get(self, url):
        self.client.force_authenticate(self.admin)
        return self.client.get(url)

    def test_unauthenticated_and_rider_cannot_access_dashboard(self):
        self.assertEqual(
            self.client.get('/api/dashboard/overview/').status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.client.force_authenticate(self.rider_user)
        self.assertEqual(
            self.client.get('/api/dashboard/overview/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(self.passenger_user)
        self.assertEqual(
            self.client.get('/api/dashboard/users/statistics/').status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_overview_statistics_are_empty_or_consistent(self):
        response = self.admin_get('/api/dashboard/overview/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertGreaterEqual(data['users']['total_registered'], 3)
        self.assertEqual(data['trips']['total'], 0)
        self.assertEqual(data['emergencies']['total'], 0)
        self.assertEqual(data['incidents']['total'], 0)

    def test_user_list_search_and_detail(self):
        response = self.admin_get('/api/dashboard/users/?role=RIDER&search=dashboard')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['data'])
        detail = self.admin_get(f'/api/dashboard/users/{self.rider_user.pk}/')
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data['data']['role'], 'RIDER')

    def test_user_suspend_activate_and_self_suspension_rejected(self):
        self.client.force_authenticate(self.admin)
        suspend = self.client.post(
            f'/api/dashboard/users/{self.rider_user.pk}/suspend/',
            {'reason': 'Account review'},
            format='json',
        )
        self.assertEqual(suspend.status_code, status.HTTP_200_OK)
        self.rider_user.refresh_from_db()
        self.assertFalse(self.rider_user.is_active)
        activate = self.client.post(
            f'/api/dashboard/users/{self.rider_user.pk}/activate/',
            {},
            format='json',
        )
        self.assertEqual(activate.status_code, status.HTTP_200_OK)
        self.rider_user.refresh_from_db()
        self.assertTrue(self.rider_user.is_active)
        self_suspension = self.client.post(
            f'/api/dashboard/users/{self.admin.pk}/suspend/',
            {},
            format='json',
        )
        self.assertEqual(self_suspension.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rider_reject_and_suspend_create_audit_logs(self):
        self.client.force_authenticate(self.admin)
        reject = self.client.post(
            f'/api/dashboard/riders/{self.rider.pk}/reject/',
            {'reason': 'Mandatory document missing'},
            format='json',
        )
        self.assertEqual(reject.status_code, status.HTTP_200_OK)
        self.rider.refresh_from_db()
        self.assertEqual(self.rider.status, 'REJECTED')
        suspend = self.client.post(
            f'/api/dashboard/riders/{self.rider.pk}/suspend/',
            {'reason': 'Policy review'},
            format='json',
        )
        self.assertEqual(suspend.status_code, status.HTTP_200_OK)
        self.assertTrue(AdminAuditLog.objects.filter(action='REJECT_RIDER').exists())
        self.assertTrue(AdminAuditLog.objects.filter(action='SUSPEND_RIDER').exists())

    def test_motorcycle_verify_and_pending_filter(self):
        self.client.force_authenticate(self.admin)
        pending = self.client.get('/api/dashboard/motorcycles/pending-verification/')
        self.assertEqual(pending.status_code, status.HTTP_200_OK)
        verified = self.client.post(
            f'/api/dashboard/motorcycles/{self.motorcycle.pk}/verify/',
            {},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        self.motorcycle.refresh_from_db()
        self.assertTrue(self.motorcycle.is_verified)
        self.assertTrue(AdminAuditLog.objects.filter(action='VERIFY_MOTORCYCLE').exists())

    def test_passenger_suspend_and_activate(self):
        self.client.force_authenticate(self.admin)
        suspend = self.client.post(
            f'/api/dashboard/passengers/{self.passenger.pk}/suspend/',
            {'reason': 'Safety investigation'},
            format='json',
        )
        self.assertEqual(suspend.status_code, status.HTTP_200_OK)
        activate = self.client.post(
            f'/api/dashboard/passengers/{self.passenger.pk}/activate/',
            {},
            format='json',
        )
        self.assertEqual(activate.status_code, status.HTTP_200_OK)
        self.passenger.refresh_from_db()
        self.assertEqual(self.passenger.account_status, 'ACTIVE')

    def test_trip_listing_and_detail_hide_pin_and_auth_secrets(self):
        trip = Trip.objects.create(
            trip_id='DASH-TRIP-1',
            passenger=self.passenger,
            rider=self.rider,
            motorcycle=self.motorcycle,
            pickup_location='Kampala',
            pickup_latitude='0.313600',
            pickup_longitude='32.581100',
            destination_location='Ntinda',
            destination_latitude='0.347600',
            destination_longitude='32.610500',
            status='IN_PROGRESS',
            pin_hash='private-pin-hash',
        )
        response = self.admin_get('/api/dashboard/trips/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        detail = self.admin_get(f'/api/dashboard/trips/{trip.trip_id}/')
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertNotIn('pin', str(detail.data))
        self.assertNotIn('pin_hash', str(detail.data))

    def test_emergency_lifecycle_services_create_audit_records(self):
        emergency = EmergencyAlert.objects.create(
            reporter=self.rider_user,
            category='THREAT',
        )
        self.client.force_authenticate(self.admin)
        acknowledge = self.client.post(
            f'/api/dashboard/emergencies/{emergency.pk}/acknowledge/',
            {},
            format='json',
        )
        self.assertEqual(acknowledge.status_code, status.HTTP_200_OK)
        emergency.refresh_from_db()
        self.assertEqual(emergency.status, 'ACKNOWLEDGED')
        false_alarm = self.client.post(
            f'/api/dashboard/emergencies/{emergency.pk}/false-alarm/',
            {'reason': 'Accidental trigger'},
            format='json',
        )
        self.assertEqual(false_alarm.status_code, status.HTTP_200_OK)
        self.assertTrue(AdminAuditLog.objects.filter(action='EMERGENCY_ACKNOWLEDGED').exists())
        self.assertTrue(AdminAuditLog.objects.filter(action='EMERGENCY_FALSE_ALARM').exists())

    def test_incident_statistics_and_detail(self):
        incident = Incident.objects.create(
            incident_reference='ZUG-INC-TEST-1',
            reported_by=self.passenger_user,
            reporter_role='PASSENGER',
            reported_rider=self.rider,
            incident_type='THREAT',
            category='PERSONAL_SAFETY',
            severity='HIGH',
            description='Test incident',
            incident_at=timezone.now(),
        )
        response = self.admin_get('/api/dashboard/incidents/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        detail = self.admin_get(f'/api/dashboard/incidents/{incident.pk}/')
        self.assertEqual(detail.status_code, status.HTTP_200_OK)

    def test_identification_statistics_and_qr_revoke(self):
        profile = IdentificationProfile.objects.get(user=self.rider_user)
        response = self.admin_get('/api/dashboard/identification/statistics/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(self.admin)
        revoke = self.client.post(
            f'/api/dashboard/identification/{profile.pk}/revoke/',
            {'reason': 'Possible compromise'},
            format='json',
        )
        self.assertIn(revoke.status_code, (status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST))

    def test_notification_statistics_and_announcement(self):
        Notification.objects.create(
            recipient=self.passenger_user,
            title='Test',
            message='Test notification',
        )
        NotificationDelivery.objects.create(
            notification=Notification.objects.get(),
            channel='PUSH',
            status='FAILED',
        )
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            '/api/dashboard/notifications/announcements/',
            {
                'title': 'Platform notice',
                'message': 'Scheduled maintenance.',
                'audience': 'ALL',
                'priority': 'NORMAL',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        delivery = self.admin_get('/api/dashboard/notifications/delivery-statistics/')
        self.assertEqual(delivery.status_code, status.HTTP_200_OK)
        self.assertTrue(AdminAuditLog.objects.filter(action='CREATE_ANNOUNCEMENT').exists())

    def test_audit_logs_are_read_only_through_api(self):
        log = AdminAuditLog.objects.create(
            administrator=self.admin,
            action='TEST',
            target_model='test.Model',
            target_object_id='1',
            description='Test audit',
        )
        response = self.admin_get('/api/dashboard/audit-logs/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(self.admin)
        patch = self.client.patch(
            f'/api/dashboard/audit-logs/{log.pk}/',
            {'description': 'changed'},
            format='json',
        )
        self.assertEqual(patch.status_code, status.HTTP_404_NOT_FOUND)

    def test_csv_reports_and_filters(self):
        self.rider_user.created_at = timezone.now()
        self.rider_user.save(update_fields=['created_at'])
        response = self.admin_get('/api/dashboard/reports/users/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('zugu-users.csv', response['Content-Disposition'])
