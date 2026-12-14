import logging
import os
from threading import Lock

from django.conf import settings
from django.utils import timezone

from notifications.models import DeviceToken, NotificationDelivery

logger = logging.getLogger(__name__)
_firebase_lock = Lock()


def _firebase_app():
    if not getattr(settings, 'FIREBASE_ENABLED', False):
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials
    except ImportError:
        logger.warning('Firebase push requested but firebase-admin is not installed.')
        return None

    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    credential_path = getattr(settings, 'FIREBASE_CREDENTIALS_PATH', '')
    project_id = getattr(settings, 'FIREBASE_PROJECT_ID', '')
    if not credential_path or not os.path.isfile(credential_path) or not project_id:
        logger.warning('Firebase push is enabled but credentials or project configuration is unavailable.')
        return None

    with _firebase_lock:
        try:
            return firebase_admin.get_app()
        except ValueError:
            credential = credentials.Certificate(credential_path)
            return firebase_admin.initialize_app(credential, {'projectId': project_id})


def send_push_notification(notification):
    delivery, _ = NotificationDelivery.objects.get_or_create(
        notification=notification,
        channel='PUSH',
    )
    delivery.attempts += 1
    try:
        app = _firebase_app()
    except Exception as exc:
        delivery.status = 'FAILED'
        delivery.error_message = type(exc).__name__
        delivery.save(update_fields=['attempts', 'status', 'error_message'])
        logger.warning(
            'Firebase initialization failed (notification_id=%s, error=%s).',
            notification.pk,
            type(exc).__name__,
        )
        return False
    if app is None:
        delivery.status = 'FAILED'
        delivery.error_message = 'Firebase is not configured.'
        delivery.save(update_fields=['attempts', 'status', 'error_message'])
        return False

    try:
        from firebase_admin import messaging
    except ImportError:
        delivery.status = 'FAILED'
        delivery.error_message = 'firebase-admin is unavailable.'
        delivery.save(update_fields=['attempts', 'status', 'error_message'])
        return False

    tokens = list(DeviceToken.objects.filter(user=notification.recipient, is_active=True))
    if not tokens:
        delivery.status = 'FAILED'
        delivery.error_message = 'No active device tokens.'
        delivery.save(update_fields=['attempts', 'status', 'error_message'])
        return False

    succeeded = 0
    errors = []
    for device in tokens:
        try:
            message = messaging.Message(
                notification=messaging.Notification(
                    title=notification.title,
                    body=notification.message,
                ),
                data={
                    str(key): str(value)
                    for key, value in notification.data.items()
                    if key not in {'national_id', 'document_number', 'phone_number', 'address'}
                },
                token=device.device_token,
            )
            messaging.send(message, app=app)
            device.last_used_at = timezone.now()
            device.save(update_fields=['last_used_at', 'updated_at'])
            succeeded += 1
        except (messaging.UnregisteredError, messaging.SenderIdMismatchError):
            device.is_active = False
            device.save(update_fields=['is_active', 'updated_at'])
            errors.append('Unregistered device token.')
        except Exception as exc:
            errors.append(type(exc).__name__)
            logger.warning(
                'Firebase notification delivery failed (notification_id=%s, device_id=%s, error=%s).',
                notification.pk,
                device.pk,
                type(exc).__name__,
            )

    delivery.status = 'SENT' if succeeded else 'FAILED'
    delivery.sent_at = timezone.now() if succeeded else None
    delivery.error_message = '' if succeeded else '; '.join(errors[:3]) or 'Push delivery failed.'
    delivery.save(update_fields=['attempts', 'status', 'sent_at', 'error_message'])
    return bool(succeeded)
