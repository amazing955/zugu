from django.urls import path
from .chat import TripChatView

from .views import (
    TripRequestView, PassengerTripListView, TripDetailView, TripCancelView,
    AvailableTripRequestsView, RiderTripListView, TripAcceptView,
    TripRevealPinView, TripVerifyPinView, TripArrivedView, TripStartView,
    TripCompleteView, TripLocationView, TripLocationsView, TripHistoryView,
    PassengerTripHistoryView, RiderTripHistoryView,
    PassengerTripDashboardView, RiderTripDashboardView,
    AdminFareCorrectionView, TripCashPaymentConfirmView,
    TripRatingCreateView, PromoCodeValidateView, TripDeclineView, FareEstimateView,
)

urlpatterns = [
    path('fare/estimate/', FareEstimateView.as_view(), name='fare-estimate'),
    path('promo/validate/', PromoCodeValidateView.as_view(), name='promo-validate'),
    path('request/', TripRequestView.as_view(), name='trip-request'),
    path('my-trips/', PassengerTripListView.as_view(), name='passenger-trips'),
    path('passenger/history/', PassengerTripHistoryView.as_view(), name='passenger-trip-history'),
    path('passenger/dashboard/', PassengerTripDashboardView.as_view(), name='passenger-trip-dashboard'),
    path('rider/available/', AvailableTripRequestsView.as_view(), name='available-trips'),
    path('rider/my-trips/', RiderTripListView.as_view(), name='rider-trips'),
    path('rider/history/', RiderTripHistoryView.as_view(), name='rider-trip-history'),
    path('rider/dashboard/', RiderTripDashboardView.as_view(), name='rider-trip-dashboard'),
    path('<str:trip_id>/chat/', TripChatView.as_view(), name='trip-chat'),
    path('<str:trip_id>/', TripDetailView.as_view(), name='trip-detail'),
    path('<str:trip_id>/decline/', TripDeclineView.as_view(), name='trip-decline'),
    path('<str:trip_id>/payment/confirm-cash/', TripCashPaymentConfirmView.as_view(), name='trip-payment-cash-confirm'),
    path('<str:trip_id>/rate/', TripRatingCreateView.as_view(), name='trip-rate'),
    path('<str:trip_id>/cancel/', TripCancelView.as_view(), name='trip-cancel'),
    path('<str:trip_id>/accept/', TripAcceptView.as_view(), name='trip-accept'),
    path('<str:trip_id>/reveal-pin/', TripRevealPinView.as_view(), name='trip-reveal-pin'),
    path('<str:trip_id>/verify-pin/', TripVerifyPinView.as_view(), name='trip-verify-pin'),
    path('<str:trip_id>/arrived/', TripArrivedView.as_view(), name='trip-arrived'),
    path('<str:trip_id>/start/', TripStartView.as_view(), name='trip-start'),
    path('<str:trip_id>/complete/', TripCompleteView.as_view(), name='trip-complete'),
    path('<str:trip_id>/location/', TripLocationView.as_view(), name='trip-location'),
    path('<str:trip_id>/locations/', TripLocationsView.as_view(), name='trip-locations'),
    path('<str:trip_id>/history/', TripHistoryView.as_view(), name='trip-history'),
    path('admin/<str:trip_id>/fare-correct/', AdminFareCorrectionView.as_view(), name='trip-fare-correct'),
]
