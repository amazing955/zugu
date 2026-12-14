import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    retry_kwargs={'max_retries': 3},
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=60,
    time_limit=90,
)
def deliver_push_notification(self, notification_id):
    from notifications.models import Notification
    from notifications.services.push_service import send_push_notification

    notification = Notification.objects.filter(pk=notification_id).first()
    if notification is None:
        return
    from notifications.models import NotificationDelivery

    if NotificationDelivery.objects.filter(
        notification=notification,
        channel='PUSH',
        status='SENT',
    ).exists():
        return
    if not send_push_notification(notification):
        delivery = NotificationDelivery.objects.filter(
            notification=notification,
            channel='PUSH',
        ).first()
        if delivery and delivery.error_message != 'No active device tokens.':
            raise RuntimeError('Push notification delivery failed.')
