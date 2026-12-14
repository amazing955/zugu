from django.urls import path

from .views import AdminAnnouncementView, AdminNotificationStatisticsView

urlpatterns = [
    path('announcements/', AdminAnnouncementView.as_view(), name='notification-announcements'),
    path('statistics/', AdminNotificationStatisticsView.as_view(), name='notification-statistics'),
]
