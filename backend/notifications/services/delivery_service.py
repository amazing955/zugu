import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from notifications.models import NotificationDelivery

logger = logging.getLogger(__name__)


def broadcast_notification(notification):
    delivery, _ = NotificationDelivery.objects.get_or_create(
        notification=notification,
        channel='WEBSOCKET',
    )
    delivery.attempts += 1
    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            raise RuntimeError('No channel layer is configured.')
        async_to_sync(channel_layer.group_send)(
            f'notifications_user_{notification.recipient_id}',
            {
                'type': 'notification.created',
                'notification': notification_payload(notification),
            },
        )
        delivery.status = 'SENT'
        delivery.sent_at = timezone.now()
        delivery.error_message = ''
        delivery.save(update_fields=['attempts', 'status', 'sent_at', 'error_message'])
        return True
    except Exception as exc:
        delivery.status = 'FAILED'
        delivery.error_message = type(exc).__name__
        delivery.save(update_fields=['attempts', 'status', 'error_message'])
        logger.warning('WebSocket notification dispatch failed (notification_id=%s, error=%s).', notification.pk, type(exc).__name__)
        return False


def notification_payload(notification):
    return {
        'id': notification.pk,
        'title': notification.title,
        'message': notification.message,
        'notification_type': notification.notification_type,
        'priority': notification.priority,
        'is_read': notification.is_read,
        'created_at': notification.created_at.isoformat(),
        'data': notification.data,
    }
