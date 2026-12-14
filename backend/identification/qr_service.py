from io import BytesIO

import qrcode
from django.conf import settings


def verification_url(reference):
    base_url = getattr(settings, 'ZUGU_PUBLIC_BASE_URL', 'http://localhost:8000').rstrip('/')
    return f'{base_url}/api/identification/public/verify/{reference}/'


def render_qr(reference):
    image = qrcode.make(verification_url(reference))
    output = BytesIO()
    image.save(output, format='PNG')
    output.seek(0)
    return output

