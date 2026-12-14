from pathlib import Path
import warnings

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


ALLOWED_IMAGE_FORMATS = {
    'JPEG': '.jpg',
    'PNG': '.png',
    'WEBP': '.webp',
}
def validate_evidence_file(uploaded_file):
    max_size = getattr(settings, 'INCIDENT_MAX_EVIDENCE_SIZE', 10 * 1024 * 1024)
    if uploaded_file.size <= 0 or uploaded_file.size > max_size:
        raise ValidationError(f'Evidence files must be no larger than {max_size} bytes.')

    extension = Path(uploaded_file.name).suffix.lower()
    try:
        uploaded_file.seek(0)
        if extension == '.pdf':
            if uploaded_file.read(5) != b'%PDF-':
                raise ValidationError('The uploaded file is not a valid PDF.')
            uploaded_file.seek(0)
            return 'DOCUMENT', 'application/pdf', '.pdf'

        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(uploaded_file) as image:
                image_format = image.format
                image.verify()
        if image_format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError('Only JPEG, PNG, WebP images and PDF documents are accepted.')
        if extension not in {ALLOWED_IMAGE_FORMATS[image_format], '.jpeg'}:
            raise ValidationError('The file extension does not match its actual image type.')
        content_type = {
            'JPEG': 'image/jpeg',
            'PNG': 'image/png',
            'WEBP': 'image/webp',
        }[image_format]
        uploaded_file.seek(0)
        return 'IMAGE', content_type, ALLOWED_IMAGE_FORMATS[image_format]
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,
        ValueError,
    ) as exc:
        raise ValidationError('The uploaded file is not a supported image or PDF.') from exc
    finally:
        uploaded_file.seek(0)
