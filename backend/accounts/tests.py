import re
import json
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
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

    def test_phone_verification_accepts_local_and_international_uganda_formats(self):
        cases = (
            ("+256700000012", "+256700000012"),
            ("0700000013", "+256700000013"),
            ("070 000 0014", "+256700000014"),
        )
        for supplied, expected in cases:
            with self.subTest(phone=supplied):
                cache.clear()
                with patch("accounts.services.phone_verification.send_sms") as send_sms:
                    response = self.client.post(
                        reverse("phone-verification-request"),
                        {"phone_number": supplied},
                        format="json",
                    )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(send_sms.call_args.args[0], expected)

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


class EgoSmsTests(SimpleTestCase):
    @override_settings(
        EGOSMS_API_USERNAME="test-username",
        EGOSMS_API_PASSWORD="test-password",
        EGOSMS_API_URL="https://comms.egosms.co/api/v1/json/",
        EGOSMS_SENDER_ID="ZUGU",
    )
    @patch("accounts.services.sms.urlopen")
    def test_sms_uses_egosms_json_api_and_returns_provider_reference(self, mocked_urlopen):
        response = mocked_urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps({
            "Status": "OK",
            "Cost": 35,
            "MsgFollowUpUniqueCode": "EGO-test-reference",
        }).encode()

        result = send_sms("+256700000001", "Test message")

        request = mocked_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode())
        self.assertEqual(request.full_url, "https://comms.egosms.co/api/v1/json/")
        self.assertEqual(request.get_header("Content-type"), "application/json")
        self.assertEqual(payload["method"], "SendSms")
        self.assertEqual(payload["userdata"], {
            "username": "test-username",
            "password": "test-password",
        })
        self.assertEqual(payload["msgdata"][0]["number"], "256700000001")
        self.assertEqual(payload["msgdata"][0]["message"], "Test message")
        self.assertEqual(payload["msgdata"][0]["senderid"], "ZUGU")
        self.assertEqual(result["provider_reference"], "EGO-test-reference")

    @override_settings(
        EGOSMS_API_USERNAME="",
        EGOSMS_API_PASSWORD="",
        EGOSMS_API_URL="https://comms.egosms.co/api/v1/json/",
    )
    def test_missing_credentials_fail_without_network_request(self):
        with patch("accounts.services.sms.urlopen") as mocked_urlopen:
            with self.assertRaises(SMSProviderUnavailable):
                send_sms("+256700000001", "Test message")
        mocked_urlopen.assert_not_called()

    @override_settings(
        EGOSMS_API_USERNAME="test-username",
        EGOSMS_API_PASSWORD="test-password",
        EGOSMS_API_URL="https://attacker.example/api/v1/json/",
    )
    def test_unapproved_endpoint_is_rejected(self):
        with patch("accounts.services.sms.urlopen") as mocked_urlopen:
            with self.assertRaises(ImproperlyConfigured):
                send_sms("+256700000001", "Test message")
        mocked_urlopen.assert_not_called()

    @override_settings(
        EGOSMS_API_USERNAME="test-username",
        EGOSMS_API_PASSWORD="test-password",
        EGOSMS_API_URL="https://comms.egosms.co/api/v1/json/",
        EGOSMS_SENDER_ID="",
    )
    def test_provider_failure_is_detected_even_when_http_response_is_successful(self):
        response = BytesIO(json.dumps({
            "Status": "Failed",
            "Message": "Insufficient balance",
        }).encode())
        with patch("accounts.services.sms.urlopen", return_value=response):
            with self.assertRaises(SMSProviderUnavailable):
                send_sms("+256700000001", "Test message")

    @override_settings(
        EGOSMS_API_USERNAME="test-username",
        EGOSMS_API_PASSWORD="test-password",
        EGOSMS_API_URL="https://comms.egosms.co/api/v1/json/",
        EGOSMS_SENDER_ID="",
    )
    def test_default_sender_id_is_egosms(self):
        response = BytesIO(json.dumps({"Status": "OK"}).encode())
        with patch("accounts.services.sms.urlopen", return_value=response) as mocked_urlopen:
            send_sms("+256700000001", "Test message")
        payload = json.loads(mocked_urlopen.call_args.args[0].data.decode())
        self.assertEqual(payload["msgdata"][0]["senderid"], "EgoSMS")
