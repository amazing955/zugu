import logging

from django.db import transaction

from .models import AdminAuditLog

logger = logging.getLogger(__name__)


@transaction.atomic
def log_admin_action(
    administrator,
    *,
    action,
    target_model,
    target_object_id,
    description,
    previous_values=None,
    new_values=None,
    request=None,
):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR') if request else None
    ip_address = (
        forwarded.split(',')[0].strip()
        if forwarded
        else request.META.get('REMOTE_ADDR')
        if request
        else None
    )
    user_agent = request.META.get('HTTP_USER_AGENT', '')[:500] if request else ''
    return AdminAuditLog.objects.create(
        administrator=administrator,
        action=action,
        target_model=target_model,
        target_object_id=str(target_object_id),
        description=description,
        previous_values=previous_values or {},
        new_values=new_values or {},
        ip_address=ip_address,
        user_agent=user_agent,
    )
