from django.urls import path

from .views import (
    PassengerProfileCreateView,
    PassengerProfileMeView,
    PassengerProfileUpdateView,
    PassengerProfileCompletionView,
    PassengerEmergencyContactListCreateView,
    PassengerEmergencyContactDetailView,
    SetPrimaryEmergencyContactView,
    PassengerDocumentListCreateView,
    PassengerDocumentDetailView,
    ProtectedPassengerDocumentView,
    PassengerVerificationStatusView,
    PassengerAccountStatusView,
    PassengerDashboardView,
    PublicPassengerIdentificationView,
)

urlpatterns = [
    path('profile/create/', PassengerProfileCreateView.as_view()),
    path('me/', PassengerProfileMeView.as_view()),
    path('me/update/', PassengerProfileUpdateView.as_view()),
    path('profile/completion/', PassengerProfileCompletionView.as_view()),
    path('emergency-contacts/', PassengerEmergencyContactListCreateView.as_view()),
    path('emergency-contacts/<int:pk>/', PassengerEmergencyContactDetailView.as_view()),
    path('emergency-contacts/<int:pk>/set-primary/', SetPrimaryEmergencyContactView.as_view()),
    path('verification/documents/', PassengerDocumentListCreateView.as_view()),
    path('verification/documents/<int:pk>/', PassengerDocumentDetailView.as_view()),
    path('verification/documents/<int:pk>/file/', ProtectedPassengerDocumentView.as_view()),
    path('verification/status/', PassengerVerificationStatusView.as_view()),
    path('account/status/', PassengerAccountStatusView.as_view()),
    path('dashboard/', PassengerDashboardView.as_view()),
    path('public/<str:passenger_id>/', PublicPassengerIdentificationView.as_view()),
]
