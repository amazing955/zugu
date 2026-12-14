from django.urls import path

from .views import (
    PendingPassengerVerificationsView,
    AdminPassengerVerificationDetailView,
    AdminPassengerVerificationDecisionView,
    AdminPassengerDocumentDecisionView,
    AdminPassengerAccountActionView,
)

urlpatterns = [
    path('pending-verifications/', PendingPassengerVerificationsView.as_view()),
    path('verifications/<int:pk>/', AdminPassengerVerificationDetailView.as_view()),
    path('verifications/<int:pk>/<str:action>/', AdminPassengerVerificationDecisionView.as_view()),
    path('documents/<int:pk>/<str:action>/', AdminPassengerDocumentDecisionView.as_view()),
    path('<int:pk>/<str:action>/', AdminPassengerAccountActionView.as_view()),
]
