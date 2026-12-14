import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import PhoneVerification
from .sms import SMSProviderUnavailable, send_sms


OTP_LENGTH = 6
OTP_EXPIRY = timedelta(minutes=5)
OTP_RESEND_COOLDOWN = timedelta(seconds=60)
OTP_SEND_WINDOW = timedelta(hours=1)
OTP_MAX_SENDS_PER_WINDOW = 5
OTP_MAX_ATTEMPTS = 5

User = get_user_model()


class PhoneVerificationRateLimited(Exception):
    pass


def normalize_ugandan_phone_number(value):
    phone_number = re.sub(r'[\s()-]', '', value)
    if phone_number.startswith('0'):
        phone_number = f'+256{phone_number[1:]}'
    elif phone_number.startswith('256'):
        phone_number = f'+{phone_number}'

    if not re.fullmatch(r'\+256[0-9]{9}', phone_number):
        raise ValidationError('Enter a valid Uganda phone number, for example +2567XXXXXXXX.')
    return phone_number


def _code_digest(phone_number, code):
    value = f'{phone_number}:{code}'.encode('utf-8')
    return hmac.new(settings.SECRET_KEY.encode('utf-8'), value, hashlib.sha256).hexdigest()


@transaction.atomic
def request_phone_verification(phone_number):
    now = timezone.now()
    if User.objects.filter(phone_number=phone_number).exists():
        raise ValidationError({'phone_number': 'This phone number is already registered.'})

    verification = (
        PhoneVerification.objects.select_for_update()
        .filter(phone_number=phone_number)
        .first()
    )
    if verification and now - verification.last_sent_at < OTP_RESEND_COOLDOWN:
        raise PhoneVerificationRateLimited
    if verification and now - verification.send_window_started_at < OTP_SEND_WINDOW:
        if verification.sends_in_window >= OTP_MAX_SENDS_PER_WINDOW:
            raise PhoneVerificationRateLimited

    code = f'{secrets.randbelow(10 ** OTP_LENGTH):0{OTP_LENGTH}d}'
    send_window_started_at = now
    sends_in_window = 1
    if verification and now - verification.send_window_started_at < OTP_SEND_WINDOW:
        send_window_started_at = verification.send_window_started_at
        sends_in_window = verification.sends_in_window + 1

    if verification is None:
        verification = PhoneVerification(phone_number=phone_number)
    verification.code_hash = _code_digest(phone_number, code)
    verification.expires_at = now + OTP_EXPIRY
    verification.last_sent_at = now
    verification.send_window_started_at = send_window_started_at
    verification.sends_in_window = sends_in_window
    verification.failed_attempts = 0
    verification.save()

    try:
        response = send_sms(
            phone_number,
            f'Your ZUGU verification code is {code}. It expires in 5 minutes. Do not share it.',
        )
    except SMSProviderUnavailable:
        verification.delete()
        raise

    return response


@transaction.atomic
def register_with_phone_verification(validated_data):
    phone_number = validated_data['phone_number']
    code = validated_data.pop('verification_code')
    verification = (
        PhoneVerification.objects.select_for_update()
        .filter(phone_number=phone_number)
        .first()
    )
    if verification is None:
        return None

    now = timezone.now()
    if verification.expires_at <= now or verification.failed_attempts >= OTP_MAX_ATTEMPTS:
        verification.delete()
        return None

    if not hmac.compare_digest(verification.code_hash, _code_digest(phone_number, code)):
        verification.failed_attempts += 1
        verification.save(update_fields=['failed_attempts'])
        return None

    validated_data.pop('password2')
    password = validated_data.pop('password')
    user = User.objects.create_user(
        password=password,
        phone_number_verified_at=now,
        **validated_data,
    )
    verification.delete()
    return user
