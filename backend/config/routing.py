from django.urls import re_path

from trips.consumers import TripTrackingConsumer
from notifications.routing import websocket_urlpatterns as notification_websocket_urlpatterns
from emergency.routing import websocket_urlpatterns as emergency_websocket_urlpatterns

websocket_urlpatterns = [
    re_path(r'^ws/trips/(?P<trip_id>[^/]+)/tracking/$', TripTrackingConsumer.as_asgi()),
] + notification_websocket_urlpatterns + emergency_websocket_urlpatterns
