from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from trips.models import Trip

from .models import IdentificationLog, IdentificationProfile, QRReference, TripIdentityVerification
from .permissions import IsIdentificationAdministrator
from .qr_service import render_qr, verification_url
from .serializers import (
    AdminIdentificationLogsResponseSerializer,
    AdminIdentificationResponseSerializer,
    AdminIdentificationActionSerializer,
    AdminIdentificationLogSerializer,
    AdminIdentificationSerializer,
    AdminTripIdentityVerificationSerializer,
    IdentificationAdminListResponseSerializer,
    IdentificationLogSerializer,
    IdentificationLogResponseSerializer,
    IdentificationResponseSerializer,
    IdentificationSerializer,
    IdentificationStatisticsResponseSerializer,
    QRVerificationEnvelopeSerializer,
    QRVerificationRequestSerializer,
    TripIdentityHistoryResponseSerializer,
    TripIdentityHistorySerializer,
    TripIdentityVerificationSerializer,
    TripIdentityVerificationResponseSerializer,
    TripVerificationStatusResponseSerializer,
)
from .services import (
    ensure_identification,
    resolve_reference,
    revoke_qr,
    rotate_qr,
    set_identification_active,
    trip_verification_summary,
    verify_trip_identity,
)

User = get_user_model()


def _response(message, data, status_code=status.HTTP_200_OK):
    return Response(
        {'success': True, 'message': message, 'data': data},
        status=status_code,
    )


def _my_identification(user):
    try:
        return ensure_identification(user, notify=True)
    except ValueError as exc:
        raise NotFound(str(exc)) from exc


class PublicVerificationThrottle(AnonRateThrottle):
    rate = '30/hour'


class AuthenticatedScanThrottle(UserRateThrottle):
    rate = '60/hour'


class MyIdentificationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='identification_me',
        summary='Get the authenticated user’s ZUGU identification profile',
        responses=IdentificationResponseSerializer,
    )
    def get(self, request):
        identification = _my_identification(request.user)
        return _response('Identification profile retrieved.', IdentificationSerializer(identification).data)


class MyQRView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='identification_my_qr',
        summary='Retrieve a private QR code image for the authenticated user',
        responses={200: OpenApiTypes.BINARY, 404: None},
    )
    def get(self, request):
        identification = _my_identification(request.user)
        reference = QRReference.objects.filter(identification=identification, is_active=True).first()
        if reference is None or not identification.is_active:
            raise NotFound('No active QR reference is available.')
        image = render_qr(reference.reference)
        response = HttpResponse(image.getvalue(), content_type='image/png')
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response


class MyQRRegenerateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='identification_qr_regenerate',
        summary='Rotate the authenticated user’s QR reference',
        request=None,
        responses=IdentificationResponseSerializer,
    )
    def post(self, request):
        identification = _my_identification(request.user)
        if not identification.is_active:
            raise ValidationError('Reactivate your identification before generating a QR code.')
        rotate_qr(identification, request.user)
        return _response('A new QR code was generated.', IdentificationSerializer(identification).data)


class MyQRRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='identification_qr_revoke',
        summary='Revoke the authenticated user’s current QR reference',
        request=AdminIdentificationActionSerializer,
        responses=IdentificationResponseSerializer,
    )
    def post(self, request):
        identification = _my_identification(request.user)
        serializer = AdminIdentificationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        revoke_qr(
            identification,
            request.user,
            reason=serializer.validated_data['reason'] or 'OWNER_REVOKED',
        )
        return _response('The current QR code was revoked.', IdentificationSerializer(identification).data)


class QRVerificationView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AuthenticatedScanThrottle]

    @extend_schema(
        operation_id='identification_verify_qr',
        summary='Verify a scanned QR reference using current account and verification status',
        request=QRVerificationRequestSerializer,
        responses=QRVerificationEnvelopeSerializer,
        examples=[
            OpenApiExample(
                'Verified rider with a verified motorcycle',
                response_only=True,
                value={
                    'success': True,
                    'message': 'QR verification completed.',
                    'data': {
                        'outcome': 'VALID_AND_VERIFIED',
                        'identity': {
                            'identification_number': 'ZUG-RID-000001',
                            'identification_type': 'RIDER',
                            'display_name': 'ZUGU Rider',
                            'profile_photo_url': None,
                            'verification_status': 'VERIFIED',
                            'account_status': 'ACTIVE',
                            'is_eligible': True,
                            'identity_match': True,
                            'last_verification_at': '2026-11-24T00:00:00Z',
                            'motorcycle_verification_status': 'VERIFIED',
                            'motorcycle': {
                                'registration_number': 'UAB 123X',
                                'make': 'Bajaj',
                                'model': 'Boxer',
                                'color': 'Black',
                                'verification_status': 'VERIFIED',
                            },
                        },
                    },
                },
            ),
        ],
    )
    def post(self, request):
        serializer = QRVerificationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        _, result = resolve_reference(
            serializer.validated_data['secure_reference'],
            initiated_by=request.user,
        )
        return _response('QR verification completed.', result)


class PublicQRVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PublicVerificationThrottle]

    @extend_schema(
        operation_id='identification_public_qr_verify',
        summary='Publicly verify a secure QR reference',
        responses=QRVerificationEnvelopeSerializer,
    )
    def get(self, request, secure_reference):
        _, result = resolve_reference(secure_reference)
        return _response('QR verification completed.', result)


class TripIdentityVerificationView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AuthenticatedScanThrottle]

    expected_type = None

    @extend_schema(
        summary='Verify the expected trip participant using their QR code',
        request=QRVerificationRequestSerializer,
        responses=TripIdentityVerificationResponseSerializer,
    )
    def post(self, request, trip_id):
        trip = get_object_or_404(Trip.objects.select_related('passenger__user', 'rider__user'), trip_id=trip_id)
        serializer = QRVerificationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session_reference = request.headers.get('X-Session-Reference', '')[:100]
        try:
            verification = verify_trip_identity(
                trip,
                request.user,
                serializer.validated_data['secure_reference'],
                self.expected_type,
                session_reference,
            )
        except PermissionError as exc:
            raise PermissionDenied(str(exc)) from exc
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        return _response(
            'Trip identity check recorded.',
            TripIdentityVerificationSerializer(verification).data,
            status.HTTP_201_CREATED,
        )


class VerifyTripRiderView(TripIdentityVerificationView):
    expected_type = 'RIDER'

    @extend_schema(
        operation_id='identification_trip_verify_rider',
        summary='Verify the rider assigned to a trip using their QR code',
        request=QRVerificationRequestSerializer,
        responses=TripIdentityVerificationResponseSerializer,
    )
    def post(self, request, trip_id):
        return super().post(request, trip_id)


class VerifyTripPassengerView(TripIdentityVerificationView):
    expected_type = 'PASSENGER'

    @extend_schema(
        operation_id='identification_trip_verify_passenger',
        summary='Verify the passenger assigned to a trip using their QR code',
        request=QRVerificationRequestSerializer,
        responses=TripIdentityVerificationResponseSerializer,
    )
    def post(self, request, trip_id):
        return super().post(request, trip_id)


class TripVerificationStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='identification_trip_verification_status',
        summary='Get identity confirmation status for a trip participant',
        responses=TripVerificationStatusResponseSerializer,
    )
    def get(self, request, trip_id):
        trip = get_object_or_404(
            Trip.objects.select_related('passenger__user', 'rider__user'),
            trip_id=trip_id,
        )
        if request.user.pk not in {
            trip.passenger.user_id,
            trip.rider.user_id if trip.rider else None,
        } and not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied('Only this trip’s participants can view identity verification status.')
        return _response('Trip identity status retrieved.', trip_verification_summary(trip))


class MyIdentificationHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='identification_my_history',
        summary='Get identification scans initiated by the authenticated user',
        responses=IdentificationLogResponseSerializer,
    )
    def get(self, request):
        logs = IdentificationLog.objects.filter(initiated_by=request.user).select_related(
            'associated_trip',
        )[:100]
        return _response('Identification history retrieved.', IdentificationLogSerializer(logs, many=True).data)


class TripIdentityHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='identification_trip_history',
        summary='Get identity-verification history for a trip participant',
        responses=TripIdentityHistoryResponseSerializer,
    )
    def get(self, request, trip_id):
        trip = get_object_or_404(Trip.objects.select_related('passenger__user', 'rider__user'), trip_id=trip_id)
        if request.user.pk not in {
            trip.passenger.user_id,
            trip.rider.user_id if trip.rider else None,
        } and not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied('Only this trip’s participants can view identity history.')
        records = trip.identity_verifications.order_by('timestamp')
        if not (request.user.is_staff or request.user.is_superuser):
            records = records.filter(Q(verified_user=request.user) | Q(expected_participant=request.user))
        return _response(
            'Trip identity history retrieved.',
            TripIdentityHistorySerializer(records, many=True).data,
        )


class AdminIdentificationListView(APIView):
    permission_classes = [IsIdentificationAdministrator]

    @extend_schema(
        operation_id='identification_admin_list',
        summary='List identification profiles without exposing QR secrets',
        parameters=[
            OpenApiParameter('search', str, OpenApiParameter.QUERY),
            OpenApiParameter('identification_type', str, OpenApiParameter.QUERY),
            OpenApiParameter('is_active', bool, OpenApiParameter.QUERY),
        ],
        responses={200: IdentificationAdminListResponseSerializer},
    )
    def get(self, request):
        queryset = IdentificationProfile.objects.select_related('user').annotate(
            active_reference_count=Count('qr_references', filter=Q(qr_references__is_active=True)),
        )
        search = request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(identification_number__icontains=search)
                | Q(user__username__icontains=search)
            )
        identification_type = request.query_params.get('identification_type')
        if identification_type:
            queryset = queryset.filter(identification_type=identification_type)
        is_active = request.query_params.get('is_active')
        if is_active is not None:
            if is_active.lower() not in {'true', 'false'}:
                raise ValidationError({'is_active': 'Use true or false.'})
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        return _response('Identification profiles retrieved.', AdminIdentificationSerializer(queryset, many=True).data)


class AdminIdentificationLogsView(APIView):
    permission_classes = [IsIdentificationAdministrator]

    @extend_schema(
        operation_id='identification_admin_logs',
        summary='Review identification and QR revocation logs',
        parameters=[
            OpenApiParameter('outcome', str, OpenApiParameter.QUERY),
            OpenApiParameter('identification_type', str, OpenApiParameter.QUERY),
        ],
        responses={200: AdminIdentificationLogsResponseSerializer},
    )
    def get(self, request):
        queryset = IdentificationLog.objects.select_related('initiated_by', 'scanned_identification', 'associated_trip')
        if request.query_params.get('outcome'):
            queryset = queryset.filter(outcome=request.query_params['outcome'])
        if request.query_params.get('identification_type'):
            queryset = queryset.filter(identification_type=request.query_params['identification_type'])
        logs = queryset[:200]
        trip_checks = TripIdentityVerification.objects.select_related('trip', 'verified_user', 'expected_participant')[:200]
        return _response('Identification logs retrieved.', {
            'logs': AdminIdentificationLogSerializer(logs, many=True).data,
            'trip_verifications': AdminTripIdentityVerificationSerializer(trip_checks, many=True).data,
        })


class AdminIdentificationStatisticsView(APIView):
    permission_classes = [IsIdentificationAdministrator]

    @extend_schema(
        operation_id='identification_admin_statistics',
        summary='Get aggregate identification and trip verification statistics',
        responses=IdentificationStatisticsResponseSerializer,
    )
    def get(self, request):
        total_profiles = IdentificationProfile.objects.count()
        active_profiles = IdentificationProfile.objects.filter(is_active=True)
        data = {
            'total_identifications': total_profiles,
            'active_identifications': active_profiles.count(),
            'active_rider_identifications': active_profiles.filter(identification_type='RIDER').count(),
            'active_passenger_identifications': active_profiles.filter(identification_type='PASSENGER').count(),
            'total_scans': IdentificationLog.objects.count(),
            'successful_scans': IdentificationLog.objects.filter(outcome='VALID_AND_VERIFIED').count(),
            'mismatches': TripIdentityVerification.objects.filter(identity_matches=False).count(),
            'revoked_scans': IdentificationLog.objects.filter(outcome='REVOKED_QR').count(),
            'trip_identity_checks': TripIdentityVerification.objects.count(),
        }
        return _response('Identification statistics retrieved.', data)


class AdminIdentificationActionView(APIView):
    permission_classes = [IsIdentificationAdministrator]

    def post(self, request, identification_id, action):
        identification = get_object_or_404(IdentificationProfile, pk=identification_id)
        serializer = AdminIdentificationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if action == 'revoke':
            revoke_qr(
                identification,
                request.user,
                reason=serializer.validated_data['reason'] or 'ADMIN_REVOKED',
            )
            message = 'Identification QR revoked.'
        elif action == 'activate':
            set_identification_active(identification, request.user, True)
            message = 'Identification activated.'
        elif action == 'suspend':
            set_identification_active(identification, request.user, False)
            message = 'Identification deactivated.'
        else:
            raise Http404
        identification.refresh_from_db()
        return _response(message, AdminIdentificationSerializer(identification).data)

class AdminIdentificationRevokeView(AdminIdentificationActionView):
    @extend_schema(
        operation_id='identification_admin_revoke',
        summary='Revoke an identification QR reference',
        request=AdminIdentificationActionSerializer,
        responses=IdentificationResponseSerializer,
    )
    def post(self, request, identification_id):
        return super().post(request, identification_id, 'revoke')


class AdminIdentificationActivateView(AdminIdentificationActionView):
    @extend_schema(
        operation_id='identification_admin_activate',
        summary='Activate an identification profile and issue a new QR if needed',
        request=AdminIdentificationActionSerializer,
        responses=IdentificationResponseSerializer,
    )
    def post(self, request, identification_id):
        return super().post(request, identification_id, 'activate')


class AdminIdentificationSuspendView(AdminIdentificationActionView):
    @extend_schema(
        operation_id='identification_admin_suspend',
        summary='Suspend an identification profile and revoke its active QR',
        request=AdminIdentificationActionSerializer,
        responses=AdminIdentificationResponseSerializer,
    )
    def post(self, request, identification_id):
        return super().post(request, identification_id, 'suspend')
