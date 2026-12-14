from django.urls import path
from .views import PendingRidersView, AdminRiderDetailView, AdminRiderDecisionView, AdminDocumentReviewView

urlpatterns = [
    path('pending/', PendingRidersView.as_view(), name='admin-riders-pending'),
    path('<int:pk>/', AdminRiderDetailView.as_view(), name='admin-rider-detail'),
    path('<int:pk>/<str:action>/', AdminRiderDecisionView.as_view(), name='admin-rider-action'),
]
