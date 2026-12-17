import json
import logging
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


logger = logging.getLogger(__name__)


class SMSProviderUnavailable(Exception):
    pass


def send_sms(phone_number, message):
    """
    Send one transactional SMS through the EgoSMS/Pahappa Comms JSON API.

    Credentials are read only from Django settings, which are populated from
    environment variables. Never log credentials or message contents.
    """
    username = getattr(settings, 'EGOSMS_API_USERNAME', '')
    password = getattr(settings, 'EGOSMS_API_PASSWORD', '')
    if not username or not password:
        raise SMSProviderUnavailable('EgoSMS API credentials are not configured.')

    endpoint = getattr(
        settings,
        'EGOSMS_API_URL',
        'https://comms.egosms.co/api/v1/json/',
    )
    parsed_endpoint = urlparse(endpoint)
    if (
        parsed_endpoint.scheme != 'https'
        or parsed_endpoint.hostname != 'comms.egosms.co'
        or parsed_endpoint.path.rstrip('/') != '/api/v1/json'
        or parsed_endpoint.query
        or parsed_endpoint.fragment
    ):
        raise ImproperlyConfigured(
            'EGOSMS_API_URL must be the official HTTPS EgoSMS JSON API endpoint.'
        )

    recipient = str(phone_number).strip().lstrip('+')
    if not re.fullmatch(r'[0-9]{10,15}', recipient):
        raise ValueError('EgoSMS recipient must be an international phone number.')

    sender_id = getattr(settings, 'EGOSMS_SENDER_ID', '').strip() or 'EgoSMS'
    if len(sender_id) > 11:
        raise ImproperlyConfigured('EGOSMS_SENDER_ID must not exceed 11 characters.')

    payload = {
        'method': 'SendSms',
        'userdata': {
            'username': username,
            'password': password,
        },
        'msgdata': [{
            'number': recipient,
            'message': str(message),
            'senderid': sender_id,
            'priority': 1,
        }],
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Accept': 'application/json',
            'Content-Type': 'application/json',
        },
        method='POST',
    )

    try:
        with urlopen(request, timeout=10) as response:
            response_data = json.loads(response.read(1024 * 1024).decode('utf-8'))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning('EgoSMS request failed (%s).', type(exc).__name__)
        raise SMSProviderUnavailable('EgoSMS could not accept the SMS request.') from exc

    if not isinstance(response_data, dict) or str(response_data.get('Status', '')).lower() != 'ok':
        provider_message = (
            str(response_data.get('Message', 'Unknown provider response'))[:120]
            if isinstance(response_data, dict)
            else 'Invalid provider response'
        )
        logger.warning('EgoSMS rejected SMS submission: %s', provider_message)
        raise SMSProviderUnavailable('EgoSMS did not accept the SMS request.')

    return {
        'provider_reference': str(response_data.get('MsgFollowUpUniqueCode', ''))[:255],
    }
