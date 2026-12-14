from django.urls import path
from .views import AdminDocumentReviewView

urlpatterns = [
    path('<int:pk>/<str:decision>/', AdminDocumentReviewView.as_view(), name='admin-rider-document-review'),
]
