from django.urls import path
from .views import RiderApplicationRegistrationView, RiderRegistrationView, MyRiderProfileView, UpdateRiderProfileView, RiderAvailabilityView, RiderLocationUpdateView
from .views import (
    MotorcycleListCreateView, MotorcycleDetailView, SetPrimaryMotorcycleView,
    RiderDocumentListCreateView, RiderDocumentDetailView, ProtectedDocumentView,
    EmergencyContactListCreateView, EmergencyContactDetailView,
    SubmitVerificationView, VerificationStatusView, PendingRidersView,
    AdminRiderDetailView, AdminRiderDecisionView, AdminDocumentReviewView,
    AccountStatusView, RiderDashboardView, RiderIdentificationView,
    RiderQrCodeView, PublicRiderIdentificationView,
)

urlpatterns = [
    path('register/', RiderRegistrationView.as_view(), name='rider-register'),
    path('register-application/', RiderApplicationRegistrationView.as_view(), name='rider-application-register'),
    path('me/', MyRiderProfileView.as_view(), name='my-rider-profile'),
    path('me/update/', UpdateRiderProfileView.as_view(), name='update-rider-profile'),
    path('availability/', RiderAvailabilityView.as_view(), name='rider-availability'),
    path('location/', RiderLocationUpdateView.as_view(), name='rider-location-update'),
    path('motorcycles/', MotorcycleListCreateView.as_view(), name='motorcycle-list-create'),
    path('motorcycles/<int:pk>/', MotorcycleDetailView.as_view(), name='motorcycle-detail'),
    path('motorcycles/<int:pk>/primary/', SetPrimaryMotorcycleView.as_view(), name='motorcycle-primary'),
    path('documents/', RiderDocumentListCreateView.as_view(), name='rider-document-list-create'),
    path('documents/<int:pk>/', RiderDocumentDetailView.as_view(), name='rider-document-detail'),
    path('documents/<int:pk>/file/', ProtectedDocumentView.as_view(), name='rider-document-file'),
    path('emergency-contacts/', EmergencyContactListCreateView.as_view(), name='emergency-contact-list-create'),
    path('emergency-contacts/<int:pk>/', EmergencyContactDetailView.as_view(), name='emergency-contact-detail'),
    path('verification/submit/', SubmitVerificationView.as_view(), name='verification-submit'),
    path('verification/status/', VerificationStatusView.as_view(), name='verification-status'),
    path('account/status/', AccountStatusView.as_view(), name='account-status'),
    path('dashboard/', RiderDashboardView.as_view(), name='rider-dashboard'),
    path('identification/', RiderIdentificationView.as_view(), name='rider-identification'),
    path('qr-code/', RiderQrCodeView.as_view(), name='rider-qr-code'),
    path('public/<str:zugu_id>/', PublicRiderIdentificationView.as_view(), name='public-rider-identification'),
    path('admin/pending/', PendingRidersView.as_view(), name='admin-pending-riders'),
    path('admin/<int:pk>/', AdminRiderDetailView.as_view(), name='admin-rider-detail'),
    path('admin/<int:pk>/<str:action>/', AdminRiderDecisionView.as_view(), name='admin-rider-action'),
    path('admin-documents/<int:pk>/<str:decision>/', AdminDocumentReviewView.as_view(), name='admin-document-review'),
]
