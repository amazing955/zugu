import re
from urllib.parse import urlparse

from rest_framework.exceptions import ValidationError


REFERENCE_PATTERN = re.compile(r'^[A-Za-z0-9_-]{40,64}$')


def normalize_reference(value):
    value = value.strip()
    if value.startswith(('https://', 'http://')):
        parsed = urlparse(value)
        value = parsed.path.rstrip('/').split('/')[-1]
    if not REFERENCE_PATTERN.fullmatch(value):
        raise ValidationError({'secure_reference': 'Provide a valid QR reference or verification URL.'})
    return value

