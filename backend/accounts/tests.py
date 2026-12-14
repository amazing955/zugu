import re
import json
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.services.sms import SMSProviderUnavailable, send_sms

User = get_user_model()


class AccountApiTests(APITestCase):
    password = "Zugu-Test-Password-927!"

    def create_account(self, role="PASSENGER"):
        return User.objects.create_user(
            username=f"test-{role.lower()}",
            password=self.password,
            email="test@example.com",
            phone_number="+256700000001",
            role=role,
        )

    def login(self, username="test-passenger"):
        response = self.client.post(
            reverse("user-login"),
            {"username": username, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data

    def test_registration_creates_a_passenger_account(self):
        phone_number = "+256700000002"
        with patch("accounts.services.phone_verification.send_sms") as send_sms:
            requested = self.client.post(
                reverse("phone-verification-request"),
                {"phone_number": phone_number},
                format="json",
            )
        self.assertEqual(requested.status_code, status.HTTP_200_OK)
        code = re.search(r"\b\d{6}\b", send_sms.call_args.args[1]).group()

        response = self.client.post(
            reverse("user-register"),
            {
                "username": "new-passenger",
                "email": "new@example.com",
                "phone_number": phone_number,
                "password": self.password,
                "password2": self.password,
                "verification_code": code,
                "role": "PASSENGER",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username="new-passenger")
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(user.role, "PASSENGER")
        self.assertIsNotNone(user.phone_number_verified_at)
        self.assertFalse(user.is_verified)

    def test_registration_requires_a_valid_phone_verification_code(self):
        response = self.client.post(
            reverse("user-register"),
            {
                "username": "unverified-user",
                "phone_number": "+256700000009",
                "password": self.password,
                "password2": self.password,
                "role": "PASSENGER",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="unverified-user").exists())

    def test_invalid_phone_verification_code_does_not_create_account(self):
        phone_number = "+256700000010"
        with patch("accounts.services.phone_verification.send_sms"):
            self.client.post(
                reverse("phone-verification-request"),
                {"phone_number": phone_number},
                format="json",
            )
        response = self.client.post(
            reverse("user-register"),
            {
                "username": "bad-code-user",
                "phone_number": phone_number,
                "password": self.password,
                "password2": self.password,
                "verification_code": "000000",
                "role": "PASSENGER",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="bad-code-user").exists())

    def test_phone_verification_failure_returns_service_unavailable(self):
        with patch(
            "accounts.services.phone_verification.send_sms",
            side_effect=SMSProviderUnavailable("provider failure"),
        ):
            response = self.client.post(
                reverse("phone-verification-request"),
                {"phone_number": "+256700000011"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn("provider failure", str(response.data))

    def test_login_accepts_uganda_phone_number_as_identifier(self):
        user = self.create_account()
        response = self.client.post(
            reverse("user-login"),
            {"username": "0700000001", "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["id"], user.id)

    def test_login_profile_update_and_token_refresh(self):
        user = self.create_account()
        user.phone_number_verified_at = timezone.now()
        user.save(update_fields=["phone_number_verified_at"])
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        profile = self.client.get(reverse("current-user"))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data["user"]["username"], "test-passenger")

        update = self.client.patch(
            reverse("update-profile"),
            {"email": "updated@example.com", "phone_number": "+256700000003"},
            format="json",
        )
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        self.assertEqual(update.data["user"]["email"], "updated@example.com")
        self.assertIsNone(User.objects.get(pk=user.pk).phone_number_verified_at)

        refreshed = self.client.post(
            reverse("token-refresh"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)
        self.assertIn("access", refreshed.data)

    def test_password_change_and_logout(self):
        self.create_account()
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        changed = self.client.post(
            reverse("change-password"),
            {
                "current_password": self.password,
                "new_password": "Another-Zugu-Password-319!",
                "confirm_password": "Another-Zugu-Password-319!",
            },
            format="json",
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK)
        self.assertTrue(User.objects.get(username="test-passenger").check_password("Another-Zugu-Password-319!"))

        logged_out = self.client.post(
            reverse("logout"),
            {"refresh": tokens["refresh"]},
            format="json",
        )
        self.assertEqual(logged_out.status_code, status.HTTP_200_OK)


class AfricaTalkingSMSTests(SimpleTestCase):
    @override_settings(
        AFRICASTALKING_USERNAME="sandbox",
        AFRICASTALKING_API_KEY="test-api-key",
        AFRICASTALKING_SMS_URL="https://api.sandbox.africastalking.com/version1/messaging",
        AFRICASTALKING_SENDER_ID="",
    )
    @patch("accounts.services.sms.urlopen")
    def test_sms_uses_configured_sandbox_endpoint_and_api_key(self, mocked_urlopen):
        response = mocked_urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({
            "SMSMessageData": {
                "Recipients": [{"statusCode": 101, "messageId": "AT-test-ref"}],
            },
        }).encode()

        result = send_sms("+256700000001", "Test message")

        request = mocked_urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.sandbox.africastalking.com/version1/messaging")
        self.assertEqual(request.get_header("Apikey"), "test-api-key")
        self.assertIn(b"username=sandbox", request.data)
        self.assertIn(b"to=%2B256700000001", request.data)
        self.assertEqual(result["provider_reference"], "AT-test-ref")

    @override_settings(
        AFRICASTALKING_USERNAME="sandbox",
        AFRICASTALKING_API_KEY="",
        AFRICASTALKING_SMS_URL="https://api.sandbox.africastalking.com/version1/messaging",
    )
    def test_missing_api_key_fails_without_network_request(self):
        with patch("accounts.services.sms.urlopen") as mocked_urlopen:
            with self.assertRaises(SMSProviderUnavailable):
                send_sms("+256700000001", "Test message")
        mocked_urlopen.assert_not_called()

    @override_settings(
        AFRICASTALKING_USERNAME="sandbox",
        AFRICASTALKING_API_KEY="test-api-key",
        AFRICASTALKING_SMS_URL="https://attacker.example/version1/messaging",
    )
    def test_unapproved_sms_endpoint_is_rejected(self):
        with patch("accounts.services.sms.urlopen") as mocked_urlopen:
            with self.assertRaises(ImproperlyConfigured):
                send_sms("+256700000001", "Test message")
        mocked_urlopen.assert_not_called()
