from channels.generic.websocket import AsyncJsonWebsocketConsumer


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        self.user_id = user.pk
        self.group_name = f'notifications_user_{self.user_id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        await self.send_json({
            'type': 'error',
            'message': 'Notifications are server-managed; use the REST API to update notification state.',
        })

    async def notification_created(self, event):
        await self.send_json({
            'type': 'notification',
            'notification': event['notification'],
        })
