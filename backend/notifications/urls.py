from django.urls import path

from .views import (
    AdminAnnouncementView,
    AdminNotificationStatisticsView,
    DeviceTokenDeactivateView,
    DeviceTokenDetailView,
    DeviceTokenListCreateView,
    NotificationArchiveView,
    NotificationDetailView,
    NotificationListView,
    NotificationPreferenceView,
    NotificationReadAllView,
    NotificationReadView,
    UnreadNotificationCountView,
)

urlpatterns = [
    path('', NotificationListView.as_view(), name='notification-list'),
    path('read-all/', NotificationReadAllView.as_view(), name='notification-read-all'),
    path('unread-count/', UnreadNotificationCountView.as_view(), name='notification-unread-count'),
    path('preferences/', NotificationPreferenceView.as_view(), name='notification-preferences'),
    path('devices/', DeviceTokenListCreateView.as_view(), name='notification-devices'),
    path('devices/<int:pk>/', DeviceTokenDetailView.as_view(), name='notification-device-detail'),
    path('devices/<int:pk>/deactivate/', DeviceTokenDeactivateView.as_view(), name='notification-device-deactivate'),
    path('<int:pk>/', NotificationDetailView.as_view(), name='notification-detail'),
    path('<int:pk>/read/', NotificationReadView.as_view(), name='notification-read'),
    path('<int:pk>/archive/', NotificationArchiveView.as_view(), name='notification-archive'),
]
