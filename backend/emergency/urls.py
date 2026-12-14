from django.urls import path

from .views import (
    AdminEmergencyActiveView,
    AdminEmergencyAcknowledgeView,
    AdminEmergencyAlertsView,
    AdminEmergencyAssignView,
    AdminEmergencyDetailView,
    AdminEmergencyFalseAlarmView,
    AdminEmergencyResolveView,
    AdminEmergencyRespondView,
    AdminEmergencyStatisticsView,
    EmergencyActivityView,
    EmergencyCancelView,
    EmergencyDetailView,
    EmergencyLocationView,
    EmergencyLocationsView,
    EmergencyTriggerView,
    MyEmergencyAlertsView,
)

urlpatterns = [
    path('trigger/', EmergencyTriggerView.as_view(), name='emergency-trigger'),
    path('my-alerts/', MyEmergencyAlertsView.as_view(), name='emergency-my-alerts'),
    path('admin/alerts/', AdminEmergencyAlertsView.as_view(), name='emergency-admin-alerts'),
    path('admin/active/', AdminEmergencyActiveView.as_view(), name='emergency-admin-active'),
    path('admin/statistics/', AdminEmergencyStatisticsView.as_view(), name='emergency-admin-statistics'),
    path('admin/alerts/<int:emergency_id>/', AdminEmergencyDetailView.as_view(), name='emergency-admin-detail'),
    path('admin/alerts/<int:emergency_id>/acknowledge/', AdminEmergencyAcknowledgeView.as_view(), name='emergency-admin-acknowledge'),
    path('admin/alerts/<int:emergency_id>/respond/', AdminEmergencyRespondView.as_view(), name='emergency-admin-respond'),
    path('admin/alerts/<int:emergency_id>/resolve/', AdminEmergencyResolveView.as_view(), name='emergency-admin-resolve'),
    path('admin/alerts/<int:emergency_id>/false-alarm/', AdminEmergencyFalseAlarmView.as_view(), name='emergency-admin-false-alarm'),
    path('admin/alerts/<int:emergency_id>/assign/', AdminEmergencyAssignView.as_view(), name='emergency-admin-assign'),
    path('<int:emergency_id>/', EmergencyDetailView.as_view(), name='emergency-detail'),
    path('<int:emergency_id>/cancel/', EmergencyCancelView.as_view(), name='emergency-cancel'),
    path('<int:emergency_id>/location/', EmergencyLocationView.as_view(), name='emergency-location'),
    path('<int:emergency_id>/locations/', EmergencyLocationsView.as_view(), name='emergency-locations'),
    path('<int:emergency_id>/activity/', EmergencyActivityView.as_view(), name='emergency-activity'),
]
