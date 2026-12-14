from django.conf import settings
from django.core.files.storage import FileSystemStorage


class IncidentPrivateStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(
            location=settings.INCIDENT_PRIVATE_MEDIA_ROOT,
            base_url=None,
        )

