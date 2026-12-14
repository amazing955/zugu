from datetime import timedelta
from decimal import Decimal, InvalidOperation

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import EmergencyAlert
from .services.emergency_service import (
    ACTIVE_EMERGENCY_STATUSES,
    can_access_emergency,
    record_emergency_location,
)


class EmergencyTrackingConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.emergency_id = self.scope['url_route']['kwargs']['emergency_id']
        self.group_name = f'emergency_tracking_{self.emergency_id}'
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        access = await self.get_access(user)
        if access == 'missing':
            await self.close(code=4404)
            return
        if not access:
            await self.close(code=4403)
            return
        self.user_id = user.pk
        self.is_reporter = access == 'reporter'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if not isinstance(content, dict) or content.get('type') != 'location_update':
            await self.send_json({'type': 'error', 'message': 'Only location_update messages are accepted.'})
            return
        if not self.is_reporter:
            await self.send_json({'type': 'error', 'message': 'Only the emergency reporter can submit locations.'})
            return
        try:
            latitude = Decimal(str(content['latitude']))
            longitude = Decimal(str(content['longitude']))
            accuracy = Decimal(str(content['accuracy'])) if content.get('accuracy') is not None else None
            recorded_at = None
            if content.get('recorded_at') is not None:
                recorded_at = parse_datetime(str(content['recorded_at']))
                if recorded_at is None or not timezone.is_aware(recorded_at):
                    raise ValueError('Timestamp must be a valid timezone-aware ISO datetime.')
        except (KeyError, InvalidOperation, TypeError, ValueError):
            await self.send_json({'type': 'error', 'message': 'Invalid emergency location data.'})
            return
        if not latitude.is_finite() or not longitude.is_finite():
            await self.send_json({'type': 'error', 'message': 'Coordinates must be finite numbers.'})
            return
        if not Decimal('-90') <= latitude <= Decimal('90'):
            await self.send_json({'type': 'error', 'message': 'Latitude is out of range.'})
            return
        if not Decimal('-180') <= longitude <= Decimal('180'):
            await self.send_json({'type': 'error', 'message': 'Longitude is out of range.'})
            return
        if accuracy is not None and (
            not accuracy.is_finite() or not Decimal('0') <= accuracy <= Decimal('100000')
        ):
            await self.send_json({'type': 'error', 'message': 'Accuracy is out of range.'})
            return
        if recorded_at and recorded_at > timezone.now() + timedelta(seconds=30):
            await self.send_json({'type': 'error', 'message': 'Timestamp cannot be in the future.'})
            return

        try:
            await self.save_location(
                self.scope['user'],
                {
                    'latitude': latitude,
                    'longitude': longitude,
                    'accuracy': accuracy,
                    'recorded_at': recorded_at or timezone.now(),
                },
            )
        except DjangoValidationError as exc:
            await self.send_json({
                'type': 'error',
                'message': '; '.join(exc.messages),
            })
        except PermissionError as exc:
            await self.send_json({'type': 'error', 'message': str(exc)})

    async def emergency_location(self, event):
        if not await self.is_still_authorized():
            await self.close(code=4403)
            return
        await self.send_json(event['payload'])

    @database_sync_to_async
    def get_access(self, user):
        emergency = EmergencyAlert.objects.select_related(
            'reporter', 'trip__passenger__user', 'trip__rider__user',
        ).filter(pk=self.emergency_id).first()
        if emergency is None:
            return 'missing'
        if emergency.status not in ACTIVE_EMERGENCY_STATUSES:
            return False
        if not can_access_emergency(user, emergency):
            return False
        return 'reporter' if emergency.reporter_id == user.pk else 'participant'

    @database_sync_to_async
    def save_location(self, user, values):
        emergency = EmergencyAlert.objects.only('pk').get(pk=self.emergency_id)
        return record_emergency_location(emergency, user, values)

    @database_sync_to_async
    def is_still_authorized(self):
        user = self.scope.get('user')
        emergency = EmergencyAlert.objects.select_related(
            'trip__passenger__user', 'trip__rider__user',
        ).filter(pk=self.emergency_id).first()
        return bool(
            user
            and emergency
            and emergency.status in ACTIVE_EMERGENCY_STATUSES
            and can_access_emergency(user, emergency)
        )
