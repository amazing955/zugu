from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from accounts.models import PhoneVerification
from accounts.services.phone_verification import (
    OTP_MAX_ATTEMPTS,
    _code_digest,
    normalize_ugandan_phone_number,
)

User = get_user_model()


class GoogleAuthenticationError(Exception):
    pass


class GoogleConfigurationError(Exception):
    pass


def authenticate_google_token(token):
    client_id = getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', '')
    if not client_id:
        raise GoogleConfigurationError(
            'Google sign-in is not configured. Set GOOGLE_OAUTH_CLIENT_ID on the server.'
        )
    try:
        claims = id_token.verify_oauth2_token(token, Request(), client_id)
    except Exception as exc:
        raise GoogleAuthenticationError('Invalid Google ID token.') from exc

    email = claims.get('email')
    subject = claims.get('sub')
    if not subject or not email or claims.get('email_verified') is not True:
        raise GoogleAuthenticationError('Google must provide a verified email address.')
    return {
        'sub': subject,
        'email': email.strip().lower(),
        'name': (claims.get('name') or '').strip(),
    }


def _new_username(email):
    base = ''.join(
        character.lower() if character.isalnum() else '_'
        for character in email.split('@', 1)[0]
    ).strip('_') or 'passenger'
    base = base[:120]
    username = base
    suffix = 1
    while User.objects.filter(username=username).exists():
        username = f'{base[: max(1, 150 - len(str(suffix)) - 1)]}_{suffix}'
        suffix += 1
    return username


def create_google_passenger(identity, phone_number, verification_code):
    try:
        phone_number = normalize_ugandan_phone_number(phone_number)
    except Exception as exc:
        raise GoogleAuthenticationError('Enter a valid Uganda phone number.') from exc

    if not isinstance(verification_code, str) or len(verification_code) != 6 or not verification_code.isdigit():
        raise GoogleAuthenticationError('Enter the six-digit phone verification code.')

    error = None
    user = None
    with transaction.atomic():
        if User.objects.filter(phone_number=phone_number).exists():
            error = 'This phone number is already registered.'
        elif User.objects.filter(google_id=identity['sub']).exists():
            error = 'This Google account is already registered.'
        else:
            verification = (
                PhoneVerification.objects.select_for_update()
                .filter(phone_number=phone_number)
                .first()
            )
            if verification is None:
                error = 'Request a phone verification code first.'
            else:
                now = timezone.now()
                if verification.expires_at <= now or verification.failed_attempts >= OTP_MAX_ATTEMPTS:
                    verification.delete()
                    error = 'The verification code has expired. Request a new one.'
                else:
                    import hmac
                    if not hmac.compare_digest(
                        verification.code_hash,
                        _code_digest(phone_number, verification_code),
                    ):
                        verification.failed_attempts += 1
                        verification.save(update_fields=['failed_attempts'])
                        error = 'The phone verification code is incorrect.'
                    else:
                        user = User.objects.create_user(
                            username=_new_username(identity['email']),
                            email=identity['email'],
                            phone_number=phone_number,
                            phone_number_verified_at=now,
                            google_id=identity['sub'],
                            role='PASSENGER',
                        )
                        user.set_unusable_password()
                        user.save(update_fields=['password'])
                        verification.delete()

    # Raise only after the transaction commits so failed OTP attempts persist.
    if error:
        raise GoogleAuthenticationError(error)
    return user
