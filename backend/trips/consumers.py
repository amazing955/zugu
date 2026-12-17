from decimal import Decimal, InvalidOperation
from datetime import timedelta

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import Trip, TripLocation


ACTIVE_TRACKING_STATUSES = ('ACCEPTED', 'ARRIVED', 'IN_PROGRESS')


class TripTrackingConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.trip_id = self.scope['url_route']['kwargs']['trip_id']
        self.group_name = f"trip_tracking_{self.trip_id}"
        user = self.scope.get('user')

        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        access = await self.get_trip_access(user)
        if access == 'missing':
            await self.close(code=4404)
            return
        if access == 'forbidden':
            await self.close(code=4403)
            return
        if access == 'inactive':
            await self.close(code=4403)
            return

        self.role = access
        self.user_id = user.pk
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # Send the most recently stored rider position to a newly connected
        # passenger (or rider) so the map does not start empty after reconnecting.
        for source in ('RIDER', 'PASSENGER'):
            latest = await self.get_latest_location(source)
            if latest:
                await self.send_json({
                    'type': 'rider_location' if source == 'RIDER' else 'passenger_location',
                    'trip_id': self.trip_id,
                    'latitude': float(latest.latitude),
                    'longitude': float(latest.longitude),
                    'accuracy': float(latest.accuracy) if latest.accuracy is not None else None,
                    'speed': float(latest.speed) if latest.speed is not None else None,
                    'recorded_at': latest.recorded_at.isoformat(),
                })

    @database_sync_to_async
    def get_latest_location(self, source):
        return TripLocation.objects.filter(
            trip__trip_id=self.trip_id, source=source,
        ).order_by('-recorded_at').first()

    @database_sync_to_async
    def get_trip_access(self, user):
        trip = Trip.objects.select_related(
            'passenger__user', 'rider__user'
        ).filter(trip_id=self.trip_id).first()
        if trip is None:
            return 'missing'
        if trip.status not in ACTIVE_TRACKING_STATUSES:
            return 'inactive'

        if user.role == 'PASSENGER' and trip.passenger.user_id == user.pk:
            if trip.passenger.account_status != 'ACTIVE':
                return 'inactive'
            return 'passenger'
        if user.role == 'RIDER' and trip.rider and trip.rider.user_id == user.pk:
            if trip.rider.status != 'VERIFIED' or trip.rider.account_status != 'ACTIVE':
                return 'inactive'
            return 'rider'
        return 'forbidden'

    async def disconnect(self, code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if not isinstance(content, dict):
            await self.send_json({'type': 'error', 'message': 'Expected a JSON object.'})
            return

        message_type = content.get('type')
        if message_type != 'location_update':
            await self.send_json({
                'type': 'error',
                'message': 'Only location_update messages are accepted.',
            })
            return
        try:
            latitude = Decimal(str(content['latitude']))
            longitude = Decimal(str(content['longitude']))
            accuracy = Decimal(str(content['accuracy'])) if content.get('accuracy') is not None else None
            speed = Decimal(str(content['speed'])) if content.get('speed') is not None else None
        except (KeyError, InvalidOperation, TypeError):
            await self.send_json({'type': 'error', 'message': 'Invalid GPS coordinates.'})
            return

        if not latitude.is_finite() or not longitude.is_finite():
            await self.send_json({'type': 'error', 'message': 'GPS coordinates must be finite numbers.'})
            return
        if latitude < Decimal('-90') or latitude > Decimal('90'):
            await self.send_json({'type': 'error', 'message': 'Latitude is out of range.'})
            return
        if longitude < Decimal('-180') or longitude > Decimal('180'):
            await self.send_json({'type': 'error', 'message': 'Longitude is out of range.'})
            return
        if accuracy is not None and (
            not accuracy.is_finite() or accuracy < 0 or accuracy > Decimal('100000')
        ):
            await self.send_json({'type': 'error', 'message': 'Invalid GPS accuracy.'})
            return
        if speed is not None and (
            not speed.is_finite() or speed < 0 or speed > Decimal('300')
        ):
            await self.send_json({'type': 'error', 'message': 'Invalid GPS speed.'})
            return

        recorded_at = timezone.now()
        raw_timestamp = content.get('timestamp') or content.get('recorded_at')
        if raw_timestamp:
            parsed = parse_datetime(str(raw_timestamp))
            if parsed is None:
                await self.send_json({'type': 'error', 'message': 'Invalid GPS timestamp.'})
                return
            if timezone.is_naive(parsed):
                parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
            if parsed > timezone.now() + timedelta(seconds=30):
                await self.send_json({'type': 'error', 'message': 'GPS timestamp is in the future.'})
                return
            if timezone.now() - parsed > timedelta(minutes=5):
                await self.send_json({'type': 'error', 'message': 'GPS timestamp is too old.'})
                return
            recorded_at = parsed

        saved = await self.save_location(
            self.scope['user'].pk,
            self.scope['user'].role,
            latitude,
            longitude,
            accuracy,
            speed,
            recorded_at,
        )
        if saved == 'inactive':
            await self.send_json({'type': 'error', 'message': 'Trip is no longer active.'})
            return
        if saved == 'forbidden':
            await self.close(code=4403)
            return
        if saved == 'rate_limited':
            await self.send_json({'type': 'error', 'message': 'GPS update is too frequent.'})
            return
        if saved == 'stale_timestamp':
            await self.send_json({'type': 'error', 'message': 'GPS timestamp must be newer than the previous update.'})
            return

        location = saved
        source = 'rider' if self.role == 'rider' else 'passenger'
        response = {
            'type': f'{source}_location',
            'trip_id': self.trip_id,
            'latitude': float(latitude),
            'longitude': float(longitude),
            'accuracy': float(accuracy) if accuracy is not None else None,
            'speed': float(speed) if speed is not None else None,
            'recorded_at': location.recorded_at.isoformat(),
        }
        await self.channel_layer.group_send(
            self.group_name,
            {'type': f'{source}.location', 'payload': response},
        )

    @database_sync_to_async
    def save_location(self, user_id, user_role, latitude, longitude, accuracy, speed, recorded_at):
        with transaction.atomic():
            trip = Trip.objects.select_for_update().select_related(
                'rider__user'
            ).filter(trip_id=self.trip_id).first()
            if trip is None or trip.status not in ACTIVE_TRACKING_STATUSES:
                return 'inactive'
            if user_role == 'RIDER':
                if not trip.rider or trip.rider.user_id != user_id:
                    return 'forbidden'
                if trip.rider.status != 'VERIFIED' or trip.rider.account_status != 'ACTIVE':
                    return 'forbidden'
                source = 'RIDER'
            elif user_role == 'PASSENGER':
                if trip.passenger.user_id != user_id or trip.passenger.account_status != 'ACTIVE':
                    return 'forbidden'
                source = 'PASSENGER'
            else:
                return 'forbidden'

            latest = trip.locations.filter(source=source).order_by('-created_at').first()
            if latest and timezone.now() - latest.created_at < timedelta(seconds=3):
                return 'rate_limited'
            if latest and recorded_at <= latest.recorded_at:
                return 'stale_timestamp'

            return TripLocation.objects.create(
                trip=trip,
                source=source,
                latitude=latitude,
                longitude=longitude,
                accuracy=accuracy,
                speed=speed,
                recorded_at=recorded_at,
            )

    async def rider_location(self, event):
        if not await self.is_still_authorized():
            await self.close(code=4403)
            return
        await self.send_json(event['payload'])

    async def passenger_location(self, event):
        if not await self.is_still_authorized():
            await self.close(code=4403)
            return
        await self.send_json(event['payload'])

    @database_sync_to_async
    def is_still_authorized(self):
        trip = Trip.objects.select_related(
            'passenger', 'rider'
        ).filter(trip_id=self.trip_id).first()
        if trip is None or trip.status not in ACTIVE_TRACKING_STATUSES:
            return False
        if self.role == 'passenger':
            return (
                trip.passenger.user_id == self.user_id
                and trip.passenger.account_status == 'ACTIVE'
            )
        return bool(
            self.role == 'rider'
            and trip.rider
            and trip.rider.user_id == self.user_id
            and trip.rider.status == 'VERIFIED'
            and trip.rider.account_status == 'ACTIVE'
        )
