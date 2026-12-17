from datetime import timedelta

from django.conf import settings
from decimal import Decimal, ROUND_HALF_UP
import logging

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Count, Sum, Q
from django.http import Http404
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .models import Trip, TripLocation, TripStatusHistory, FareCorrection, TripPayment, TripRating, PromoCode, TripDecline
from .permissions import IsTripPassenger, IsTripRider, IsAuthorizedAdmin
from .serializers import (
    TripCreateSerializer, TripSerializer,
    TripLocationSerializer, TripStatusHistorySerializer,
)
from .services.fare_service import calculate_estimated_fare, haversine_km
from .services.tracking_service import validate_location, is_location_update_allowed
from .services.trip_service import (
    ACTIVE_STATUSES, generate_trip_id, change_status, issue_pin, verify_pin,
    expire_stale_trip_requests,
)

logger = logging.getLogger(__name__)


def _notify_eligible_riders_safely(trip_id):
    try:
        trip = Trip.objects.select_related('passenger__user').get(pk=trip_id)
        from notifications.services.notification_service import notify_eligible_riders
        notify_eligible_riders(trip)
    except Exception:
        logger.exception('Could not notify eligible riders for trip_id=%s.', trip_id)


def get_passenger(request):
    try:
        return request.user.passenger_profile
    except ObjectDoesNotExist as exc:
        raise NotFound("Passenger profile not found.") from exc


def get_rider(request):
    try:
        return request.user.rider_profile
    except ObjectDoesNotExist as exc:
        raise NotFound("Rider profile not found.") from exc


def get_trip(trip_id):
    trip = Trip.objects.select_related(
        'passenger__user', 'rider__user', 'motorcycle'
    ).filter(trip_id=trip_id).first()
    if not trip:
        raise Http404
    return trip


def participant_can_view(request, trip):
    passenger = getattr(request.user, 'passenger_profile', None)
    rider = getattr(request.user, 'rider_profile', None)
    if request.user.is_staff or request.user.is_superuser:
        return True
    return bool(
        (passenger and trip.passenger_id == passenger.id)
        or (rider and trip.rider_id == rider.id)
    )


class FareEstimateInputSerializer(serializers.Serializer):
    pickup_latitude = serializers.DecimalField(
        max_digits=10, decimal_places=7,
        min_value=Decimal('-90'), max_value=Decimal('90'),
    )
    pickup_longitude = serializers.DecimalField(
        max_digits=10, decimal_places=7,
        min_value=Decimal('-180'), max_value=Decimal('180'),
    )
    destination_latitude = serializers.DecimalField(
        max_digits=10, decimal_places=7,
        min_value=Decimal('-90'), max_value=Decimal('90'),
    )
    destination_longitude = serializers.DecimalField(
        max_digits=10, decimal_places=7,
        min_value=Decimal('-180'), max_value=Decimal('180'),
    )


class FareEstimateView(APIView):
    permission_classes = [IsTripPassenger]

    def post(self, request):
        serializer = FareEstimateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        fare, distance = calculate_estimated_fare(
            data['pickup_latitude'], data['pickup_longitude'],
            data['destination_latitude'], data['destination_longitude'],
        )
        return Response({
            'success': True,
            'message': 'Estimated ride fare calculated.',
            'data': {
                'calculated_fare': str(fare),
                'minimum_fare': str(fare),
                'maximum_fare': str(fare + Decimal('500')),
                'estimated_distance_km': str(distance),
                'currency': 'UGX',
            },
        })


class TripRequestView(generics.CreateAPIView):
    serializer_class = TripCreateSerializer
    permission_classes = [IsTripPassenger]

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        passenger = get_passenger(request)
        passenger = type(passenger).objects.select_for_update().get(pk=passenger.pk)
        if passenger.account_status != 'ACTIVE':
            return Response({'success': False, 'message': 'Passenger account is not active.'}, status=403)
        if passenger.trips.filter(status__in=ACTIVE_STATUSES).exists():
            return Response({'success': False, 'message': 'Passenger already has an active trip.'}, status=400)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        estimated_fare, estimated_distance = calculate_estimated_fare(
            data['pickup_latitude'], data['pickup_longitude'],
            data['destination_latitude'], data['destination_longitude'],
        )
        promo_code = (data.pop('promo_code', '') or '').strip().upper()
        discount = Decimal('0')
        promo = None
        if promo_code:
            promo = PromoCode.objects.select_for_update().filter(
                code=promo_code, is_active=True,
            ).first()
            now = timezone.now()
            if (
                not promo
                or (promo.starts_at and promo.starts_at > now)
                or (promo.expires_at and promo.expires_at < now)
                or (promo.usage_limit is not None and promo.usage_count >= promo.usage_limit)
                or estimated_fare < promo.minimum_fare
            ):
                raise serializers.ValidationError({'promo_code': 'This promo code is invalid or no longer available.'})
            if promo.discount_percent:
                discount = estimated_fare * Decimal(promo.discount_percent) / Decimal('100')
            else:
                discount = promo.discount_amount
            if promo.max_discount is not None:
                discount = min(discount, promo.max_discount)
            discount = min(discount, estimated_fare).quantize(Decimal('0.01'))
            promo.usage_count += 1
            promo.save(update_fields=['usage_count'])

        trip = Trip.objects.create(
            trip_id=generate_trip_id(),
            passenger=passenger,
            estimated_fare=max(Decimal('0'), estimated_fare - discount),
            estimated_distance_km=estimated_distance,
            estimated_duration_minutes=max(5, int(estimated_distance * 2)),
            discount_amount=discount,
            promo_code=promo_code,
            status='REQUESTED',
            **data,
        )
        TripPayment.objects.create(
            trip=trip,
            method=trip.payment_method,
            amount=trip.estimated_fare,
            currency=trip.currency,
        )
        TripStatusHistory.objects.create(
            trip=trip,
            previous_status='',
            new_status='REQUESTED',
            changed_by=request.user,
            reason='Passenger created trip request.',
        )
        if not trip.scheduled_for:
            transaction.on_commit(lambda: _notify_eligible_riders_safely(trip.pk))
        return Response({
            'success': True,
            'message': 'Trip request created.',
            'data': TripSerializer(trip).data,
        }, status=201)


class PassengerTripListView(generics.ListAPIView):
    serializer_class = TripSerializer
    permission_classes = [IsTripPassenger]

    def get_queryset(self):
        expire_stale_trip_requests()
        passenger = get_passenger(self.request)
        return passenger.trips.select_related(
            'passenger__user', 'rider__user', 'motorcycle'
        ).order_by('-requested_at')


class TripDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, trip_id):
        trip = get_trip(trip_id)
        if not participant_can_view(request, trip):
            return Response({'success': False, 'message': 'You are not authorized to view this trip.'}, status=403)
        return Response({'success': True, 'message': 'Trip retrieved.', 'data': TripSerializer(trip).data})


class TripCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, trip_id):
        reason = str(request.data.get('reason', '')).strip()
        if not reason:
            return Response({'success': False, 'message': 'A cancellation reason is required.'}, status=400)

        passenger = getattr(request.user, 'passenger_profile', None)
        rider = getattr(request.user, 'rider_profile', None)

        with transaction.atomic():
            trip = Trip.objects.select_for_update().filter(trip_id=trip_id).first()
            if not trip:
                raise Http404
            is_passenger = bool(passenger and trip.passenger_id == passenger.id)
            is_rider = bool(rider and trip.rider_id == rider.id)
            is_admin = request.user.is_staff or request.user.is_superuser
            if not (is_passenger or is_rider or is_admin):
                return Response({'success': False, 'message': 'You are not authorized to cancel this trip.'}, status=403)

            if is_passenger and trip.status == 'IN_PROGRESS':
                return Response({
                    'success': False,
                    'message': 'This trip has already started. Passengers can no longer cancel it.',
                }, status=400)
            if trip.status in ('COMPLETED', 'CANCELLED', 'EXPIRED'):
                return Response({'success': False, 'message': 'This trip cannot be cancelled.'}, status=400)

            try:
                change_status(trip, 'CANCELLED', request.user, reason)
            except ValueError as exc:
                return Response({'success': False, 'message': str(exc)}, status=400)
            trip.cancelled_by = request.user
            trip.cancellation_reason = reason
            trip.cancelled_at = timezone.now()
            trip.save(update_fields=['cancelled_by', 'cancellation_reason', 'cancelled_at', 'updated_at'])

        return Response({'success': True, 'message': 'Trip cancelled.', 'data': TripSerializer(trip).data})


class AvailableTripRequestsView(generics.ListAPIView):
    serializer_class = TripSerializer
    permission_classes = [IsTripRider]

    def get_queryset(self):
        expire_stale_trip_requests()
        rider = get_rider(self.request)
        if rider.status != 'VERIFIED' or rider.account_status != 'ACTIVE' or not rider.is_online:
            return Trip.objects.none()
        if rider.trips.filter(status__in=ACTIVE_STATUSES).exists():
            return Trip.objects.none()
        if not rider.motorcycles.filter(is_verified=True).exists():
            return Trip.objects.none()
        now = timezone.now()
        due_scheduled = Trip.objects.filter(
            status='REQUESTED',
            rider__isnull=True,
            scheduled_for__lte=now,
            dispatch_notified_at__isnull=True,
        ).values_list('pk', flat=True)
        for trip_pk in due_scheduled:
            updated = Trip.objects.filter(pk=trip_pk, dispatch_notified_at__isnull=True).update(
                dispatch_notified_at=now,
            )
            if updated:
                transaction.on_commit(lambda pk=trip_pk: _notify_eligible_riders_safely(pk))
        if (
            rider.last_latitude is None
            or rider.last_longitude is None
            or not rider.last_location_at
            or rider.last_location_at < now - timedelta(minutes=3)
        ):
            return Trip.objects.none()
        radius_km = float(getattr(settings, 'ZUGU_DISPATCH_RADIUS_KM', 15))
        candidates = Trip.objects.filter(status='REQUESTED', rider__isnull=True).filter(
            Q(scheduled_for__isnull=True) | Q(scheduled_for__lte=now)
        ).exclude(declines__rider=rider).select_related('passenger__user').distinct()
        nearby_ids = [
            trip.pk for trip in candidates
            if haversine_km(
                rider.last_latitude, rider.last_longitude,
                trip.pickup_latitude, trip.pickup_longitude,
            ) <= radius_km
        ]
        return Trip.objects.filter(pk__in=nearby_ids).select_related(
            'passenger__user'
        ).order_by('-requested_at')


class RiderTripListView(generics.ListAPIView):
    serializer_class = TripSerializer
    permission_classes = [IsTripRider]

    def get_queryset(self):
        rider = get_rider(self.request)
        return rider.trips.select_related(
            'passenger__user', 'rider__user', 'motorcycle'
        ).order_by('-requested_at')


class TripAcceptView(APIView):
    permission_classes = [IsTripRider]

    def post(self, request, trip_id):
        rider = get_rider(request)
        if rider.status != 'VERIFIED' or rider.account_status != 'ACTIVE' or not rider.is_online:
            return Response({'success': False, 'message': 'Rider must be verified, active and online to accept trips.'}, status=403)
        motorcycle_id = request.data.get('motorcycle_id')
        eligible_motorcycles = rider.motorcycles.filter(is_verified=True)
        motorcycle = eligible_motorcycles.filter(pk=motorcycle_id).first() if motorcycle_id else eligible_motorcycles.filter(is_primary=True).first()
        if not motorcycle:
            motorcycle = eligible_motorcycles.first()
        if not motorcycle:
            return Response({'success': False, 'message': 'Rider has no verified motorcycle.'}, status=400)

        with transaction.atomic():
            rider = type(rider).objects.select_for_update().get(pk=rider.pk)
            if rider.trips.filter(status__in=ACTIVE_STATUSES).exists():
                return Response({'success': False, 'message': 'Rider already has an active trip.'}, status=400)
            trip = Trip.objects.select_for_update().select_related('passenger').filter(trip_id=trip_id).first()
            if not trip:
                raise Http404
            if trip.status != 'REQUESTED' or trip.rider_id is not None:
                return Response({'success': False, 'message': 'Trip is no longer available.'}, status=400)
            if trip.scheduled_for and trip.scheduled_for > timezone.now():
                return Response({'success': False, 'message': 'This scheduled pickup is not ready for rider acceptance yet.'}, status=400)
            trip.rider = rider
            trip.motorcycle = motorcycle
            trip.accepted_at = timezone.now()
            trip.save(update_fields=['rider', 'motorcycle', 'accepted_at', 'updated_at'])
            change_status(trip, 'ACCEPTED', request.user, 'Rider accepted trip.')
            issue_pin(trip)
        return Response({
            'success': True,
            'message': 'Trip accepted.',
            'data': TripSerializer(trip).data,
        })


class TripRevealPinView(APIView):
    permission_classes = [IsTripPassenger]

    def post(self, request, trip_id):
        passenger = get_passenger(request)
        trip = get_trip(trip_id)
        if trip.passenger_id != passenger.id:
            return Response({'success': False, 'message': 'You are not authorized to reveal this PIN.'}, status=403)
        if trip.status not in ('ACCEPTED', 'ARRIVED'):
            return Response({'success': False, 'message': 'A verification PIN is not currently available.'}, status=400)
        if trip.pin_verified:
            return Response({'success': False, 'message': 'The verification PIN has already been used.'}, status=400)
        pin = issue_pin(trip)
        return Response({
            'success': True,
            'message': 'Verification PIN issued privately.',
            'data': {'verification_pin': pin, 'expires_at': trip.pin_expires_at},
        })


class PinThrottle(UserRateThrottle):
    rate = '10/minute'


class TripVerifyPinView(APIView):
    permission_classes = [IsTripRider]
    throttle_classes = [PinThrottle]

    def post(self, request, trip_id):
        rider = get_rider(request)
        trip = get_trip(trip_id)
        if trip.rider_id != rider.id:
            return Response({'success': False, 'message': 'You are not assigned to this trip.'}, status=403)
        if trip.status != 'ARRIVED':
            return Response({'success': False, 'message': 'Trip must be at arrival status before PIN verification.'}, status=400)
        supplied_pin = request.data.get('pin')
        if supplied_pin is None:
            return Response({'success': False, 'message': 'PIN is required.'}, status=400)
        try:
            verify_pin(trip, supplied_pin)
        except ValueError as exc:
            return Response({'success': False, 'message': str(exc)}, status=400)
        return Response({'success': True, 'message': 'Trip PIN verified successfully.'})


class TripArrivedView(APIView):
    permission_classes = [IsTripRider]

    def post(self, request, trip_id):
        rider = get_rider(request)
        trip = get_trip(trip_id)
        if trip.rider_id != rider.id:
            return Response({'success': False, 'message': 'You are not assigned to this trip.'}, status=403)
        if trip.status != 'ACCEPTED':
            return Response({'success': False, 'message': 'Trip must be accepted before marking arrival.'}, status=400)
        try:
            change_status(trip, 'ARRIVED', request.user, 'Rider arrived at pickup.')
        except ValueError as exc:
            return Response({'success': False, 'message': str(exc)}, status=400)
        trip.arrived_at = timezone.now()
        trip.save(update_fields=['arrived_at', 'updated_at'])
        return Response({'success': True, 'message': 'Arrival recorded.', 'data': TripSerializer(trip).data})


class TripStartView(APIView):
    permission_classes = [IsTripRider]

    @transaction.atomic
    def post(self, request, trip_id):
        rider = get_rider(request)
        trip = Trip.objects.select_for_update().filter(trip_id=trip_id).first()
        if not trip:
            raise Http404
        if trip.rider_id != rider.id:
            return Response({'success': False, 'message': 'You are not assigned to this trip.'}, status=403)
        if trip.status != 'ARRIVED':
            return Response({'success': False, 'message': 'Trip must be arrived before it can start.'}, status=400)
        if not trip.pin_verified:
            return Response({'success': False, 'message': 'Passenger PIN must be verified first.'}, status=400)
        try:
            change_status(trip, 'IN_PROGRESS', request.user, 'Trip started after PIN verification.')
        except ValueError as exc:
            return Response({'success': False, 'message': str(exc)}, status=400)
        trip.started_at = timezone.now()
        trip.save(update_fields=['started_at', 'updated_at'])
        return Response({'success': True, 'message': 'Trip started.', 'data': TripSerializer(trip).data})


class TripCompleteView(APIView):
    permission_classes = [IsTripRider]

    def post(self, request, trip_id):
        rider = get_rider(request)
        trip = get_trip(trip_id)
        if trip.rider_id != rider.id:
            return Response({'success': False, 'message': 'You are not assigned to this trip.'}, status=403)
        if trip.status != 'IN_PROGRESS':
            return Response({'success': False, 'message': 'Only an in-progress trip can be completed.'}, status=400)
        destination_latitude = request.data.get('destination_latitude', trip.destination_latitude)
        destination_longitude = request.data.get('destination_longitude', trip.destination_longitude)
        try:
            validate_location(Decimal(str(destination_latitude)), Decimal(str(destination_longitude)))
        except (ValueError, Exception) as exc:
            return Response({'success': False, 'message': str(exc)}, status=400)
        try:
            change_status(trip, 'COMPLETED', request.user, 'Rider completed trip.')
        except ValueError as exc:
            return Response({'success': False, 'message': str(exc)}, status=400)
        trip.completed_at = timezone.now()
        if trip.started_at:
            trip.actual_duration_minutes = max(0, int((trip.completed_at - trip.started_at).total_seconds() / 60))
        trip.actual_distance_km = trip.estimated_distance_km
        trip.final_fare = trip.estimated_fare
        trip.destination_latitude = Decimal(str(destination_latitude))
        trip.destination_longitude = Decimal(str(destination_longitude))
        trip.save(update_fields=[
            'completed_at', 'actual_duration_minutes', 'actual_distance_km',
            'final_fare', 'destination_latitude', 'destination_longitude', 'updated_at',
        ])
        return Response({'success': True, 'message': 'Trip completed.', 'data': TripSerializer(trip).data})


class TripLocationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, trip_id):
        trip = get_trip(trip_id)
        rider = getattr(request.user, 'rider_profile', None)
        if not rider or trip.rider_id != rider.id:
            return Response({'success': False, 'message': 'Only the assigned rider can submit locations.'}, status=403)
        if trip.status not in ('ACCEPTED', 'ARRIVED', 'IN_PROGRESS'):
            return Response({'success': False, 'message': 'Location updates are only allowed for active trips.'}, status=400)
        serializer = TripLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            validate_location(
                data['latitude'], data['longitude'],
                data.get('accuracy'), data.get('speed'),
            )
        except ValueError as exc:
            return Response({'success': False, 'message': str(exc)}, status=400)
        latest = trip.locations.filter(source='RIDER').order_by('-created_at').first()
        if not is_location_update_allowed(trip, latest):
            return Response({'success': False, 'message': 'Location updates must be at least 3 seconds apart.'}, status=429)
        location = TripLocation.objects.create(trip=trip, **data)
        return Response({
            'success': True,
            'message': 'Location recorded.',
            'data': TripLocationSerializer(location).data,
        }, status=201)


class TripLocationsView(generics.ListAPIView):
    serializer_class = TripLocationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        trip = get_trip(self.kwargs['trip_id'])
        if not participant_can_view(self.request, trip):
            return TripLocation.objects.none()
        return trip.locations.all()

    def list(self, request, *args, **kwargs):
        trip = get_trip(kwargs['trip_id'])
        if not participant_can_view(request, trip):
            return Response({'success': False, 'message': 'You are not authorized to view this route.'}, status=403)
        return super().list(request, *args, **kwargs)


class TripHistoryView(generics.ListAPIView):
    serializer_class = TripStatusHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        trip = get_trip(self.kwargs['trip_id'])
        if not participant_can_view(self.request, trip):
            return TripStatusHistory.objects.none()
        return trip.history.all()

    def list(self, request, *args, **kwargs):
        trip = get_trip(kwargs['trip_id'])
        if not participant_can_view(request, trip):
            return Response({'success': False, 'message': 'You are not authorized to view this trip history.'}, status=403)
        return super().list(request, *args, **kwargs)


class PassengerTripHistoryView(generics.ListAPIView):
    serializer_class = TripSerializer
    permission_classes = [IsTripPassenger]

    def get_queryset(self):
        expire_stale_trip_requests()
        passenger = get_passenger(self.request)
        return passenger.trips.select_related('rider__user', 'motorcycle').order_by('-requested_at')


class RiderTripHistoryView(generics.ListAPIView):
    serializer_class = TripSerializer
    permission_classes = [IsTripRider]

    def get_queryset(self):
        rider = get_rider(self.request)
        return rider.trips.select_related('passenger__user', 'motorcycle').order_by('-requested_at')


class PassengerTripDashboardView(APIView):
    permission_classes = [IsTripPassenger]

    def get(self, request):
        passenger = get_passenger(request)
        trips = passenger.trips.all()
        active = trips.filter(status__in=ACTIVE_STATUSES)
        latest = trips.order_by('-requested_at').first()
        return Response({
            'success': True,
            'message': 'Passenger trip dashboard retrieved.',
            'data': {
                'total_trips': trips.count(),
                'completed_trips': trips.filter(status='COMPLETED').count(),
                'cancelled_trips': trips.filter(status='CANCELLED').count(),
                'active_trips': active.count(),
                'latest_trip': TripSerializer(latest).data if latest else None,
                'recent_history': TripSerializer(trips.order_by('-requested_at')[:10], many=True).data,
                'current_active_trip': TripSerializer(active.order_by('-requested_at').first()).data if active.exists() else None,
            },
        })


# ZUGU retains 5% of each successfully paid rider fare.
ZUGU_COMMISSION_RATE = Decimal('0.05')
UGX_AMOUNT_PRECISION = Decimal('1')


def _rider_payment_totals(payments):
    gross = payments.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    commission = (gross * ZUGU_COMMISSION_RATE).quantize(
        UGX_AMOUNT_PRECISION,
        rounding=ROUND_HALF_UP,
    )
    return {
        'gross': gross,
        'commission': commission,
        'net': gross - commission,
    }


class RiderTripDashboardView(APIView):
    permission_classes = [IsTripRider]

    def get(self, request):
        rider = get_rider(request)
        trips = rider.trips.all()
        active = trips.filter(status__in=ACTIVE_STATUSES)
        paid_payments = TripPayment.objects.filter(trip__rider=rider, status='PAID')
        today_payments = paid_payments.filter(paid_at__date=timezone.localdate())
        totals = _rider_payment_totals(paid_payments)
        today_totals = _rider_payment_totals(today_payments)
        return Response({
            'success': True,
            'message': 'Rider trip dashboard retrieved.',
            'data': {
                'total_assigned_trips': trips.count(),
                'completed_trips': trips.filter(status='COMPLETED').count(),
                'cancelled_trips': trips.filter(status='CANCELLED').count(),
                'active_trips': active.count(),
                'available_trip_requests': Trip.objects.filter(status='REQUESTED', rider__isnull=True).count(),
                'recent_history': TripSerializer(trips.order_by('-requested_at')[:10], many=True).data,
                'total_distance_travelled': trips.filter(status='COMPLETED').aggregate(total=Sum('actual_distance_km'))['total'] or Decimal('0'),
                # Keep existing gross-fare fields for older app versions.
                'total_recorded_fare': totals['gross'],
                'today_recorded_fare': today_totals['gross'],
                'paid_trip_count': paid_payments.count(),
                # Earnings are based only on payments the rider has confirmed as paid.
                'zugu_commission_rate': str(ZUGU_COMMISSION_RATE),
                'total_gross_fare': str(totals['gross']),
                'zugu_commission_total': str(totals['commission']),
                'rider_net_earnings': str(totals['net']),
                'today_gross_fare': str(today_totals['gross']),
                'today_zugu_commission': str(today_totals['commission']),
                'today_rider_net_earnings': str(today_totals['net']),
            },
        })


class AdminFareCorrectionView(APIView):
    permission_classes = [IsAuthorizedAdmin]

    def post(self, request, trip_id):
        trip = get_trip(trip_id)
        fare = request.data.get('final_fare')
        reason = request.data.get('reason', '').strip()
        if fare is None or not reason:
            return Response({'success': False, 'message': 'Final fare and correction reason are required.'}, status=400)
        try:
            corrected_fare = Decimal(str(fare))
        except Exception:
            return Response({'success': False, 'message': 'Invalid final fare.'}, status=400)
        if corrected_fare < 0:
            return Response({'success': False, 'message': 'Final fare cannot be negative.'}, status=400)
        previous_fare = trip.final_fare or trip.estimated_fare
        with transaction.atomic():
            FareCorrection.objects.create(
                trip=trip,
                previous_fare=previous_fare,
                corrected_fare=corrected_fare,
                corrected_by=request.user,
                reason=reason,
            )
            trip.final_fare = corrected_fare
            trip.save(update_fields=['final_fare', 'updated_at'])
        return Response({
            'success': True,
            'message': 'Trip fare corrected.',
            'data': TripSerializer(trip).data,
        })


class TripCashPaymentConfirmView(APIView):
    permission_classes = [IsTripRider]

    def post(self, request, trip_id):
        rider = get_rider(request)
        trip = get_trip(trip_id)
        if trip.rider_id != rider.id:
            return Response({'success': False, 'message': 'Only the assigned rider can confirm payment.'}, status=403)
        if trip.status != 'COMPLETED':
            return Response({'success': False, 'message': 'Payment can only be confirmed after trip completion.'}, status=400)
        payment, _ = TripPayment.objects.get_or_create(
            trip=trip,
            defaults={'method': trip.payment_method, 'amount': trip.final_fare or trip.estimated_fare, 'currency': trip.currency},
        )
        if payment.method != 'CASH':
            return Response({'success': False, 'message': 'This payment method requires provider confirmation.'}, status=400)
        if payment.status == 'PAID':
            return Response({'success': True, 'message': 'Payment was already confirmed.', 'data': {'status': payment.status}})
        payment.status = 'PAID'
        payment.paid_at = timezone.now()
        payment.save(update_fields=['status', 'paid_at', 'updated_at'])
        return Response({'success': True, 'message': 'Cash payment confirmed.', 'data': {'status': payment.status, 'amount': str(payment.amount), 'currency': payment.currency}})


class TripRatingCreateView(APIView):
    permission_classes = [IsTripPassenger]

    @transaction.atomic
    def post(self, request, trip_id):
        passenger = get_passenger(request)
        trip = Trip.objects.select_for_update().select_related(
            'passenger', 'rider',
        ).filter(trip_id=trip_id).first()
        if not trip:
            raise Http404
        if trip.passenger_id != passenger.id:
            return Response({'success': False, 'message': 'You cannot rate another passenger’s trip.'}, status=403)
        if trip.status != 'COMPLETED' or not trip.rider_id:
            return Response({'success': False, 'message': 'Only completed trips with an assigned rider can be rated.'}, status=400)
        try:
            score = int(request.data.get('score'))
        except (TypeError, ValueError):
            return Response({'success': False, 'message': 'A rating from 1 to 5 is required.'}, status=400)
        if score < 1 or score > 5:
            return Response({'success': False, 'message': 'Rating must be between 1 and 5.'}, status=400)
        if TripRating.objects.filter(trip=trip).exists():
            return Response({'success': False, 'message': 'This trip has already been rated.'}, status=409)
        rating = TripRating.objects.create(
            trip=trip,
            passenger=passenger,
            rider=trip.rider,
            score=score,
            comment=str(request.data.get('comment', '')).strip()[:500],
        )
        return Response({
            'success': True,
            'message': 'Thank you for rating your ride.',
            'data': {'score': rating.score, 'comment': rating.comment},
        }, status=201)


class PromoCodeValidateView(APIView):
    permission_classes = [IsTripPassenger]

    def post(self, request):
        code = str(request.data.get('code', '')).strip().upper()
        if not code:
            return Response({'success': False, 'message': 'Enter a promo code.'}, status=400)
        promo = PromoCode.objects.filter(code=code, is_active=True).first()
        now = timezone.now()
        if (
            not promo
            or (promo.starts_at and promo.starts_at > now)
            or (promo.expires_at and promo.expires_at < now)
            or (promo.usage_limit is not None and promo.usage_count >= promo.usage_limit)
        ):
            return Response({'success': False, 'message': 'This promo code is invalid or expired.'}, status=404)
        return Response({
            'success': True,
            'message': 'Promo code is available. Discount is applied when you request the ride.',
            'data': {
                'code': promo.code,
                'discount_percent': promo.discount_percent,
                'discount_amount': str(promo.discount_amount),
                'max_discount': str(promo.max_discount) if promo.max_discount is not None else None,
                'minimum_fare': str(promo.minimum_fare),
            },
        })


class TripDeclineView(APIView):
    permission_classes = [IsTripRider]

    @transaction.atomic
    def post(self, request, trip_id):
        rider = get_rider(request)
        if not rider.is_online or rider.status != 'VERIFIED' or rider.account_status != 'ACTIVE':
            return Response({'success': False, 'message': 'Go online with an active verified rider account before declining requests.'}, status=403)
        trip = Trip.objects.select_for_update().filter(trip_id=trip_id, status='REQUESTED', rider__isnull=True).first()
        if not trip:
            return Response({'success': False, 'message': 'This request is no longer available.'}, status=404)
        decline, created = TripDecline.objects.get_or_create(
            trip=trip,
            rider=rider,
            defaults={'reason': str(request.data.get('reason', '')).strip()[:255]},
        )
        return Response({
            'success': True,
            'message': 'Request hidden from your available rides.' if created else 'Request was already declined.',
            'data': {'trip_id': trip.trip_id},
        })
