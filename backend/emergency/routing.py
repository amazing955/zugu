from django.urls import re_path

from .consumers import EmergencyTrackingConsumer

websocket_urlpatterns = [
    re_path(
        r'^ws/emergency/(?P<emergency_id>\d+)/tracking/$',
        EmergencyTrackingConsumer.as_asgi(),
    ),
]
