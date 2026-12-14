import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


logger = logging.getLogger(__name__)


class SMSProviderUnavailable(Exception):
    pass


def send_sms(phone_number, message):
    api_key = getattr(settings, 'AFRICASTALKING_API_KEY', '')
    if not api_key:
        raise SMSProviderUnavailable('Africa’s Talking API key is not configured.')

    endpoint = getattr(settings, 'AFRICASTALKING_SMS_URL', '')
    parsed_endpoint = urlparse(endpoint)
    allowed_hosts = {'api.sandbox.africastalking.com', 'api.africastalking.com'}
    if (
        parsed_endpoint.scheme != 'https'
        or parsed_endpoint.hostname not in allowed_hosts
        or parsed_endpoint.path != '/version1/messaging'
    ):
        raise ImproperlyConfigured('AFRICASTALKING_SMS_URL must be a supported HTTPS messaging endpoint.')

    payload = {
        'username': getattr(settings, 'AFRICASTALKING_USERNAME', 'sandbox'),
        'to': phone_number,
        'message': message,
    }
    sender_id = getattr(settings, 'AFRICASTALKING_SENDER_ID', '')
    if sender_id:
        payload['from'] = sender_id

    request = Request(
        endpoint,
        data=urlencode(payload).encode('utf-8'),
        headers={
            'Accept': 'application/json',
            'Content-Type': 'application/x-www-form-urlencoded',
            'apiKey': api_key,
        },
        method='POST',
    )

    try:
        with urlopen(request, timeout=10) as response:
            response_data = json.loads(response.read(1024 * 1024).decode('utf-8'))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning('Africa’s Talking SMS request failed (%s).', type(exc).__name__)
        raise SMSProviderUnavailable('Africa’s Talking could not accept the SMS request.') from exc

    recipients = (
        response_data.get('SMSMessageData', {}).get('Recipients', [])
        if isinstance(response_data, dict)
        else []
    )
    if (
        not isinstance(recipients, list)
        or not recipients
        or not isinstance(recipients[0], dict)
        or str(recipients[0].get('statusCode')) != '101'
    ):
        logger.warning('Africa’s Talking did not accept the SMS request.')
        raise SMSProviderUnavailable('Africa’s Talking did not accept the SMS request.')

    return {
        'provider_reference': str(recipients[0].get('messageId', ''))[:255],
    }
