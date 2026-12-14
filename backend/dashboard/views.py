import csv
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from accounts.models import User
from emergency.models import EmergencyAlert
from emergency.serializers import (
    EmergencyActivitySerializer,
    EmergencyLocationSerializer,
)
from emergency.services.emergency_service import (
    assign_emergency,
    transition_emergency,
)
from identification.models import (
    IdentificationLog,
    IdentificationProfile,
    QRReference,
    TripIdentityVerification,
)
from identification.services import revoke_qr
from incidents.models import Incident, IncidentEvidence
from incidents.services import (
    assign_incident,
    change_incident_status,
    request_information,
    review_evidence,
)
from notifications.models import Notification, NotificationDelivery
from notifications.services.notification_service import schedule_notification
from passengers.models import (
    PassengerAccountAction,
    PassengerProfile,
)
from passengers.services.verification_service import (
    approve_passenger,
    reject_passenger,
)
from riders.models import (
    Motorcycle,
    RiderAccountAction,
    RiderProfile,
)
from riders.services import (
    approve_rider,
    reject_rider,
)
from trips.models import Trip

from .models import AdminAuditLog
from .permissions import IsDashboardAdministrator
from .serializers import (
    AccountActionSerializer,
    AdminAuditLogSerializer,
    AdminAssignSerializer,
    AnnouncementSerializer,
    DashboardResponseSerializer,
    EmergencyActionSerializer,
    EvidenceReviewSerializer,
    IdentificationRevokeSerializer,
    IncidentAssignSerializer,
    IncidentInformationRequestSerializer,
    IncidentStatusSerializer,
    MotorcycleDecisionSerializer,
    PassengerDecisionSerializer,
    RiderDecisionSerializer,
    UserAdminUpdateSerializer,
    UserSummarySerializer,
)
from .services import log_admin_action


class DashboardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class DashboardSensitiveThrottle(UserRateThrottle):
    rate = '30/hour'


def _success(message, data, status_code=status.HTTP_200_OK):
    return Response({'success': True, 'message': message, 'data': data}, status=status_code)


def _paginated(request, view, queryset, serializer_class, message):
    paginator = DashboardPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    return Response({
        'success': True,
        'message': message,
        'data': serializer_class(page, many=True).data if serializer_class else list(page),
        'pagination': {
            'count': paginator.page.paginator.count,
            'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(),
            'previous': paginator.get_previous_link(),
        },
    })


def _service_call(callable_, *args, **kwargs):
    try:
        return callable_(*args, **kwargs)
    except DjangoValidationError as exc:
        if hasattr(exc, 'message_dict'):
            raise ValidationError(exc.message_dict) from exc
        raise ValidationError(exc.messages) from exc
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    except PermissionError as exc:
        raise PermissionDenied(str(exc)) from exc


def _date_bounds(request):
    start = parse_date(request.query_params.get('start_date', ''))
    end = parse_date(request.query_params.get('end_date', ''))
    return start, end


def _apply_date_filter(queryset, field, request):
    start, end = _date_bounds(request)
    if start:
        queryset = queryset.filter(**{f'{field}__date__gte': start})
    if end:
        queryset = queryset.filter(**{f'{field}__date__lte': end})
    return queryset


class DashboardBaseView(APIView):
    permission_classes = [IsAuthenticated, IsDashboardAdministrator]


class DashboardOverviewView(DashboardBaseView):
    @extend_schema(operation_id='dashboard_overview', responses=DashboardResponseSerializer)
    def get(self, request):
        today = timezone.localdate()
        month_start = today.replace(day=1)
        users = _apply_date_filter(User.objects.all(), 'created_at', request)
        riders = RiderProfile.objects.all()
        passengers = PassengerProfile.objects.all()
        trips = _apply_date_filter(Trip.objects.all(), 'created_at', request)
        emergencies = _apply_date_filter(EmergencyAlert.objects.all(), 'created_at', request)
        incidents = _apply_date_filter(Incident.objects.all(), 'created_at', request)
        identifications = IdentificationProfile.objects.all()
        notifications = Notification.objects.all()
        data = {
            'users': {
                'total_registered': users.count(),
                'riders': users.filter(role='RIDER').count(),
                'passengers': users.filter(role='PASSENGER').count(),
                'verified_riders': riders.filter(status='VERIFIED').count(),
                'pending_rider_verifications': riders.filter(status='UNDER_REVIEW').count(),
                'rejected_rider_verifications': riders.filter(status='REJECTED').count(),
                'suspended_riders': riders.filter(account_status='SUSPENDED').count(),
                'active_passengers': passengers.filter(account_status='ACTIVE').count(),
                'suspended_or_restricted_passengers': passengers.filter(
                    account_status__in=('SUSPENDED', 'RESTRICTED')
                ).count(),
                'new_today': User.objects.filter(created_at__date=today).count(),
                'new_this_month': User.objects.filter(created_at__date__gte=month_start).count(),
            },
            'trips': {
                'total': trips.count(),
                'today': Trip.objects.filter(requested_at__date=today).count(),
                'this_month': Trip.objects.filter(requested_at__date__gte=month_start).count(),
                'active': trips.filter(status__in=('REQUESTED', 'ACCEPTED', 'ARRIVED', 'IN_PROGRESS')).count(),
                'requested': trips.filter(status='REQUESTED').count(),
                'completed': trips.filter(status='COMPLETED').count(),
                'cancelled': trips.filter(status='CANCELLED').count(),
                'expired': trips.filter(status='EXPIRED').count(),
            },
            'emergencies': {
                'total': emergencies.count(),
                'active': emergencies.filter(status='ACTIVE').count(),
                'critical': emergencies.filter(priority='CRITICAL').count(),
                'acknowledged': emergencies.filter(status='ACKNOWLEDGED').count(),
                'responding': emergencies.filter(status='RESPONDING').count(),
                'resolved': emergencies.filter(status='RESOLVED').count(),
                'false_alarms': emergencies.filter(status='FALSE_ALARM').count(),
            },
            'incidents': {
                'total': incidents.count(),
                'pending': incidents.filter(status='SUBMITTED').count(),
                'under_review': incidents.filter(status__in=('UNDER_REVIEW', 'INVESTIGATING', 'AWAITING_INFORMATION')).count(),
                'resolved': incidents.filter(status='RESOLVED').count(),
                'rejected': incidents.filter(status='REJECTED').count(),
            },
            'identification': {
                'total_profiles': identifications.count(),
                'verified_rider_profiles': identifications.filter(
                    identification_type='RIDER', user__rider_profile__status='VERIFIED'
                ).count(),
                'verified_passenger_profiles': identifications.filter(
                    identification_type='PASSENGER', user__passenger_profile__verification_history__status='VERIFIED'
                ).distinct().count(),
                'suspended_profiles': identifications.filter(is_active=False).count(),
                'revoked_qr_references': QRReference.objects.filter(is_active=False).count(),
            },
            'notifications': {
                'total': notifications.count(),
                'unread': notifications.filter(is_read=False).count(),
                'failed_deliveries': NotificationDelivery.objects.filter(status='FAILED').count(),
                'push_deliveries': NotificationDelivery.objects.filter(channel='PUSH').values('status').annotate(count=Count('pk')),
            },
        }
        return _success('Dashboard overview retrieved.', data)


class DashboardUserListView(DashboardBaseView):
    @extend_schema(operation_id='dashboard_users', parameters=[
        OpenApiParameter('role', str), OpenApiParameter('status', str),
        OpenApiParameter('search', str), OpenApiParameter('district', str),
        OpenApiParameter('start_date', str), OpenApiParameter('end_date', str),
        OpenApiParameter('page', int), OpenApiParameter('page_size', int),
    ])
    def get(self, request):
        queryset = User.objects.all().select_related(
            'rider_profile', 'passenger_profile'
        ).order_by('-created_at')
        search = request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(username__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(phone_number__icontains=search)
            )
        role = request.query_params.get('role')
        if role:
            queryset = queryset.filter(role=role)
        is_active = request.query_params.get('status')
        if is_active:
            if is_active.lower() in {'inactive', 'suspended'}:
                queryset = queryset.filter(is_active=False)
            elif is_active.lower() == 'active':
                queryset = queryset.filter(is_active=True)
        district = request.query_params.get('district')
        if district:
            queryset = queryset.filter(
                Q(rider_profile__district__icontains=district)
                | Q(passenger_profile__district__icontains=district)
            )
        queryset = _apply_date_filter(queryset, 'created_at', request)
        return _paginated(request, self, queryset, UserSummarySerializer, 'Users retrieved.')


class DashboardUserDetailView(DashboardBaseView):
    def get(self, request, user_id):
        user = get_object_or_404(User.objects.select_related('rider_profile', 'passenger_profile'), pk=user_id)
        return _success('User retrieved.', UserSummarySerializer(user).data)

    def patch(self, request, user_id):
        user = get_object_or_404(User, pk=user_id)
        previous = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
            'phone_number': user.phone_number,
            'is_active': user.is_active,
        }
        serializer = UserAdminUpdateSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        allowed = set(serializer.validated_data)
        if 'role' in request.data:
            raise ValidationError({'role': 'Role changes are not permitted here.'})
        if user.pk == request.user.pk and 'is_active' in allowed:
            if not serializer.validated_data['is_active']:
                raise ValidationError({'is_active': 'Administrators cannot deactivate themselves here.'})
        serializer.save()
        log_admin_action(
            request.user, action='UPDATE_USER', target_model='accounts.User',
            target_object_id=user.pk, description='Administrative user information updated.',
            previous_values=previous, new_values=serializer.validated_data, request=request,
        )
        return _success('User updated.', UserSummarySerializer(user).data)


class DashboardUserStatisticsView(DashboardBaseView):
    def get(self, request):
        return _success('User statistics retrieved.', {
            'total': User.objects.count(),
            'active': User.objects.filter(is_active=True).count(),
            'administrators': User.objects.filter(role='ADMIN').count(),
            'riders': User.objects.filter(role='RIDER').count(),
            'passengers': User.objects.filter(role='PASSENGER').count(),
            'verified': User.objects.filter(is_verified=True).count(),
        })


class DashboardUserSuspendView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, user_id):
        user = get_object_or_404(User, pk=user_id)
        if user.pk == request.user.pk:
            raise ValidationError({'user': 'Administrators cannot suspend themselves.'})
        serializer = AccountActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        previous = user.is_active
        user.is_active = False
        user.save(update_fields=['is_active'])
        if hasattr(user, 'rider_profile'):
            rider = user.rider_profile
            rider.account_status = 'SUSPENDED'
            rider.save(update_fields=['account_status', 'updated_at'])
        if hasattr(user, 'passenger_profile'):
            passenger = user.passenger_profile
            passenger.account_status = 'SUSPENDED'
            passenger.save(update_fields=['account_status', 'updated_at'])
        log_admin_action(request.user, action='SUSPEND_USER', target_model='accounts.User',
                         target_object_id=user.pk, description='User account suspended.',
                         previous_values={'is_active': previous}, new_values={'is_active': False},
                         request=request)
        return _success('User suspended.', UserSummarySerializer(user).data)


class DashboardUserActivateView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, user_id):
        user = get_object_or_404(User, pk=user_id)
        user.is_active = True
        user.save(update_fields=['is_active'])
        if hasattr(user, 'rider_profile') and user.rider_profile.account_status == 'SUSPENDED':
            user.rider_profile.account_status = 'ACTIVE'
            user.rider_profile.save(update_fields=['account_status', 'updated_at'])
        if hasattr(user, 'passenger_profile') and user.passenger_profile.account_status in ('SUSPENDED', 'RESTRICTED'):
            user.passenger_profile.account_status = 'ACTIVE'
            user.passenger_profile.save(update_fields=['account_status', 'updated_at'])
        log_admin_action(request.user, action='ACTIVATE_USER', target_model='accounts.User',
                         target_object_id=user.pk, description='User account activated.',
                         previous_values={'is_active': False}, new_values={'is_active': True},
                         request=request)
        return _success('User activated.', UserSummarySerializer(user).data)


class DashboardUserRestrictView(DashboardBaseView):
    def post(self, request, user_id):
        user = get_object_or_404(User.objects.select_related('passenger_profile'), pk=user_id)
        if user.role != 'PASSENGER' or not hasattr(user, 'passenger_profile'):
            raise ValidationError({'passenger': 'Only passenger accounts can be restricted.'})
        serializer = AccountActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        passenger = user.passenger_profile
        passenger.account_status = 'RESTRICTED'
        passenger.save(update_fields=['account_status', 'updated_at'])
        PassengerAccountAction.objects.create(
            passenger=passenger, action='RESTRICTED',
            reason=serializer.validated_data['reason'] or 'Restricted by administrator.',
            performed_by=request.user,
        )
        log_admin_action(request.user, action='RESTRICT_PASSENGER', target_model='passengers.PassengerProfile',
                         target_object_id=passenger.pk, description='Passenger account restricted.',
                         new_values={'account_status': 'RESTRICTED'}, request=request)
        return _success('Passenger restricted.', {'passenger_id': passenger.pk, 'account_status': passenger.account_status})


class DashboardRiderListView(DashboardBaseView):
    def get(self, request):
        qs = RiderProfile.objects.select_related('user').prefetch_related('motorcycles').order_by('-registration_date')
        search = request.query_params.get('search', '')
        if search:
            qs = qs.filter(Q(user__username__icontains=search) | Q(zugu_id__icontains=search) | Q(district__icontains=search))
        status_filter = request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        district = request.query_params.get('district')
        if district:
            qs = qs.filter(district__icontains=district)
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': r.pk, 'username': r.user.username, 'zugu_id': r.zugu_id,
            'district': r.district, 'status': r.status,
            'account_status': r.account_status, 'is_verified': r.user.is_verified,
        } for r in page]
        return Response({'success': True, 'message': 'Riders retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardRiderPendingView(DashboardRiderListView):
    def get(self, request):
        qs = RiderProfile.objects.filter(status__in=('PENDING', 'UNDER_REVIEW')).select_related('user')
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {'id': r.pk, 'username': r.user.username, 'zugu_id': r.zugu_id, 'status': r.status}
            for r in page
        ]
        return Response({
            'success': True,
            'message': 'Pending riders retrieved.',
            'data': data,
            'pagination': {
                'count': paginator.page.paginator.count,
                'page': paginator.page.number,
                'pages': paginator.page.paginator.num_pages,
                'next': paginator.get_next_link(),
                'previous': paginator.get_previous_link(),
            },
        })


class DashboardRiderDetailView(DashboardBaseView):
    def get(self, request, rider_id):
        rider = get_object_or_404(RiderProfile.objects.select_related('user').prefetch_related(
            'motorcycles', 'documents', 'verifications'
        ), pk=rider_id)
        return _success('Rider retrieved.', {
            'id': rider.pk, 'username': rider.user.username, 'phone_number': rider.user.phone_number,
            'district': rider.district, 'status': rider.status, 'account_status': rider.account_status,
            'zugu_id': rider.zugu_id,
            'motorcycles': [{
                'id': m.pk, 'registration_number': m.registration_number, 'make': m.make,
                'model': m.model, 'is_verified': m.is_verified,
            } for m in rider.motorcycles.all()],
            'verifications': [{
                'decision': v.decision, 'comments': v.comments,
                'verified_by': v.verified_by_id, 'verified_at': v.verified_at,
            } for v in rider.verifications.all()],
        })


class DashboardRiderStatisticsView(DashboardBaseView):
    def get(self, request):
        qs = RiderProfile.objects.all()
        return _success('Rider statistics retrieved.', {
            'total': qs.count(), 'verified': qs.filter(status='VERIFIED').count(),
            'pending': qs.filter(status='UNDER_REVIEW').count(),
            'rejected': qs.filter(status='REJECTED').count(),
            'suspended': qs.filter(account_status='SUSPENDED').count(),
        })


class DashboardRiderApproveView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, rider_id):
        rider = get_object_or_404(RiderProfile.objects.select_related('user'), pk=rider_id)
        _service_call(approve_rider, rider, request.user)
        log_admin_action(request.user, action='APPROVE_RIDER', target_model='riders.RiderProfile',
                         target_object_id=rider.pk, description='Rider approved.',
                         previous_values={'status': 'UNDER_REVIEW'}, new_values={'status': 'VERIFIED'},
                         request=request)
        return _success('Rider approved.', {'id': rider.pk, 'status': rider.status})


class DashboardRiderRejectView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, rider_id):
        rider = get_object_or_404(RiderProfile.objects.select_related('user'), pk=rider_id)
        serializer = RiderDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        _service_call(reject_rider, rider, request.user, serializer.validated_data['reason'])
        log_admin_action(request.user, action='REJECT_RIDER', target_model='riders.RiderProfile',
                         target_object_id=rider.pk, description='Rider rejected.',
                         new_values={'status': 'REJECTED'}, request=request)
        return _success('Rider rejected.', {'id': rider.pk, 'status': rider.status})


class DashboardRiderSuspendView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, rider_id):
        rider = get_object_or_404(RiderProfile.objects.select_related('user'), pk=rider_id)
        serializer = RiderDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data['reason']
        if not reason:
            raise ValidationError({'reason': 'A suspension reason is required.'})
        previous = rider.account_status
        rider.account_status = 'SUSPENDED'
        rider.status = 'SUSPENDED'
        rider.save(update_fields=['account_status', 'status', 'updated_at'])
        RiderAccountAction.objects.create(rider=rider, action='SUSPENDED', reason=reason, performed_by=request.user)
        log_admin_action(request.user, action='SUSPEND_RIDER', target_model='riders.RiderProfile',
                         target_object_id=rider.pk, description='Rider suspended.',
                         previous_values={'account_status': previous},
                         new_values={'account_status': 'SUSPENDED'}, request=request)
        return _success('Rider suspended.', {'id': rider.pk, 'status': rider.status, 'account_status': rider.account_status})


class DashboardRiderReinstateView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, rider_id):
        rider = get_object_or_404(RiderProfile.objects.select_related('user'), pk=rider_id)
        previous = rider.account_status
        rider.account_status = 'ACTIVE'
        if rider.status == 'SUSPENDED':
            rider.status = 'PENDING'
        rider.save(update_fields=['account_status', 'status', 'updated_at'])
        RiderAccountAction.objects.create(rider=rider, action='REINSTATED',
                                          reason='Reinstated by administrator.', performed_by=request.user)
        log_admin_action(request.user, action='REINSTATE_RIDER', target_model='riders.RiderProfile',
                         target_object_id=rider.pk, description='Rider reinstated.',
                         previous_values={'account_status': previous},
                         new_values={'account_status': 'ACTIVE'}, request=request)
        return _success('Rider reinstated.', {'id': rider.pk, 'status': rider.status, 'account_status': rider.account_status})


class DashboardMotorcycleListView(DashboardBaseView):
    def get(self, request):
        qs = Motorcycle.objects.select_related('rider__user').order_by('-pk')
        search = request.query_params.get('search') or request.query_params.get('registration_number')
        if search:
            qs = qs.filter(registration_number__icontains=search)
        if request.query_params.get('make'):
            qs = qs.filter(make__icontains=request.query_params['make'])
        if request.query_params.get('rider'):
            qs = qs.filter(rider_id=request.query_params['rider'])
        verification = request.query_params.get('verification_status')
        if verification:
            qs = qs.filter(is_verified=verification.lower() == 'verified')
        district = request.query_params.get('district')
        if district:
            qs = qs.filter(rider__district__icontains=district)
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': m.pk, 'registration_number': m.registration_number,
            'make': m.make, 'model': m.model, 'is_verified': m.is_verified,
            'rider_id': m.rider_id,
        } for m in page]
        return Response({
            'success': True, 'message': 'Motorcycles retrieved.', 'data': data,
            'pagination': {
                'count': paginator.page.paginator.count,
                'page': paginator.page.number,
                'pages': paginator.page.paginator.num_pages,
                'next': paginator.get_next_link(),
                'previous': paginator.get_previous_link(),
            },
        })


class DashboardMotorcyclePendingView(DashboardMotorcycleListView):
    def get(self, request):
        qs = Motorcycle.objects.filter(is_verified=False).select_related('rider__user')
        return _success('Pending motorcycles retrieved.', [{
            'id': m.pk, 'registration_number': m.registration_number,
            'make': m.make, 'model': m.model, 'rider_id': m.rider_id,
        } for m in qs])


class DashboardMotorcycleDetailView(DashboardBaseView):
    def get(self, request, motorcycle_id):
        m = get_object_or_404(Motorcycle.objects.select_related('rider__user'), pk=motorcycle_id)
        return _success('Motorcycle retrieved.', {
            'id': m.pk, 'registration_number': m.registration_number,
            'make': m.make, 'model': m.model, 'color': m.color,
            'is_verified': m.is_verified, 'rider_id': m.rider_id,
        })


class DashboardMotorcycleVerifyView(DashboardBaseView):
    def post(self, request, motorcycle_id):
        m = get_object_or_404(Motorcycle.objects.select_related('rider'), pk=motorcycle_id)
        m.is_verified = True
        m.save(update_fields=['is_verified'])
        log_admin_action(request.user, action='VERIFY_MOTORCYCLE', target_model='riders.Motorcycle',
                         target_object_id=m.pk, description='Motorcycle verified.',
                         previous_values={'is_verified': False}, new_values={'is_verified': True}, request=request)
        return _success('Motorcycle verified.', {'id': m.pk, 'is_verified': True})


class DashboardMotorcycleRejectView(DashboardBaseView):
    def post(self, request, motorcycle_id):
        m = get_object_or_404(Motorcycle.objects.select_related('rider'), pk=motorcycle_id)
        serializer = MotorcycleDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data['reason']
        if not reason:
            raise ValidationError({'reason': 'A rejection reason is required.'})
        m.is_verified = False
        m.save(update_fields=['is_verified'])
        log_admin_action(request.user, action='REJECT_MOTORCYCLE', target_model='riders.Motorcycle',
                         target_object_id=m.pk, description=reason,
                         previous_values={'is_verified': True}, new_values={'is_verified': False}, request=request)
        return _success('Motorcycle rejected.', {'id': m.pk, 'is_verified': False})


class DashboardPassengerListView(DashboardBaseView):
    def get(self, request):
        qs = PassengerProfile.objects.select_related('user').prefetch_related('verification_history').order_by('-created_at')
        search = request.query_params.get('search')
        if search:
            qs = qs.filter(Q(passenger_id__icontains=search) | Q(user__username__icontains=search))
        status_filter = request.query_params.get('status')
        if status_filter:
            qs = qs.filter(account_status=status_filter)
        district = request.query_params.get('district')
        if district:
            qs = qs.filter(district__icontains=district)
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': p.pk, 'passenger_id': p.passenger_id, 'username': p.user.username,
            'district': p.district, 'account_status': p.account_status,
            'is_verified': p.user.is_verified,
        } for p in page]
        return Response({'success': True, 'message': 'Passengers retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardPassengerPendingView(DashboardPassengerListView):
    def get(self, request):
        qs = PassengerProfile.objects.filter(
            verification_history__status__in=('PENDING', 'UNDER_REVIEW')
        ).distinct().select_related('user')
        return _success('Pending passengers retrieved.', [{
            'id': p.pk, 'passenger_id': p.passenger_id, 'username': p.user.username
        } for p in qs])


class DashboardPassengerDetailView(DashboardBaseView):
    def get(self, request, passenger_id):
        p = get_object_or_404(PassengerProfile.objects.select_related('user').prefetch_related(
            'verification_history', 'documents', 'emergency_contacts'
        ), pk=passenger_id)
        latest = p.verification_history.order_by('-submitted_at', '-pk').first()
        return _success('Passenger retrieved.', {
            'id': p.pk, 'passenger_id': p.passenger_id, 'username': p.user.username,
            'district': p.district, 'account_status': p.account_status,
            'verification_status': latest.status if latest else 'PENDING',
            'verification_history': [{
                'status': v.status, 'reviewed_at': v.reviewed_at,
                'reviewed_by': v.reviewed_by_id,
            } for v in p.verification_history.all()],
        })


class DashboardPassengerStatisticsView(DashboardBaseView):
    def get(self, request):
        qs = PassengerProfile.objects.all()
        return _success('Passenger statistics retrieved.', {
            'total': qs.count(), 'active': qs.filter(account_status='ACTIVE').count(),
            'suspended': qs.filter(account_status='SUSPENDED').count(),
            'restricted': qs.filter(account_status='RESTRICTED').count(),
            'verified': qs.filter(user__is_verified=True).count(),
        })


class DashboardPassengerVerifyView(DashboardBaseView):
    def post(self, request, passenger_id):
        p = get_object_or_404(PassengerProfile.objects.select_related('user'), pk=passenger_id)
        serializer = PassengerDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = _service_call(approve_passenger, p, request.user, serializer.validated_data['comments'])
        log_admin_action(request.user, action='VERIFY_PASSENGER', target_model='passengers.PassengerProfile',
                         target_object_id=p.pk, description='Passenger verified.',
                         new_values={'verification_status': 'VERIFIED'}, request=request)
        return _success('Passenger verified.', {'id': p.pk, 'status': record.status})


class DashboardPassengerSuspendView(DashboardBaseView):
    def post(self, request, passenger_id):
        p = get_object_or_404(PassengerProfile.objects.select_related('user'), pk=passenger_id)
        serializer = AccountActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not serializer.validated_data['reason']:
            raise ValidationError({'reason': 'A suspension reason is required.'})
        p.account_status = 'SUSPENDED'
        p.save(update_fields=['account_status', 'updated_at'])
        PassengerAccountAction.objects.create(passenger=p, action='SUSPENDED',
                                              reason=serializer.validated_data['reason'], performed_by=request.user)
        log_admin_action(request.user, action='SUSPEND_PASSENGER', target_model='passengers.PassengerProfile',
                         target_object_id=p.pk, description='Passenger suspended.',
                         new_values={'account_status': 'SUSPENDED'}, request=request)
        return _success('Passenger suspended.', {'id': p.pk, 'account_status': p.account_status})


class DashboardPassengerActivateView(DashboardBaseView):
    def post(self, request, passenger_id):
        p = get_object_or_404(PassengerProfile.objects.select_related('user'), pk=passenger_id)
        p.account_status = 'ACTIVE'
        p.save(update_fields=['account_status', 'updated_at'])
        PassengerAccountAction.objects.create(passenger=p, action='ACTIVATED',
                                              reason='Activated by administrator.', performed_by=request.user)
        log_admin_action(request.user, action='ACTIVATE_PASSENGER', target_model='passengers.PassengerProfile',
                         target_object_id=p.pk, description='Passenger activated.',
                         new_values={'account_status': 'ACTIVE'}, request=request)
        return _success('Passenger activated.', {'id': p.pk, 'account_status': p.account_status})


class DashboardTripListView(DashboardBaseView):
    def get(self, request):
        qs = Trip.objects.select_related(
            'passenger__user', 'rider__user', 'motorcycle'
        ).order_by('-requested_at')
        status_filter = request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        if request.query_params.get('rider'):
            qs = qs.filter(rider_id=request.query_params['rider'])
        if request.query_params.get('passenger'):
            qs = qs.filter(passenger_id=request.query_params['passenger'])
        if request.query_params.get('trip_id'):
            qs = qs.filter(trip_id__icontains=request.query_params['trip_id'])
        pickup = request.query_params.get('pickup')
        if pickup:
            qs = qs.filter(pickup_location__icontains=pickup)
        destination = request.query_params.get('destination')
        if destination:
            qs = qs.filter(destination_location__icontains=destination)
        qs = _apply_date_filter(qs, 'requested_at', request)
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': t.pk, 'trip_id': t.trip_id, 'status': t.status,
            'passenger_id': t.passenger_id,
            'passenger_name': t.passenger.user.get_full_name() or t.passenger.user.username,
            'rider_id': t.rider_id,
            'rider_name': (t.rider.user.get_full_name() or t.rider.user.username) if t.rider else None,
            'motorcycle_registration': t.motorcycle.registration_number if t.motorcycle else None,
            'pickup_location': t.pickup_location, 'destination_location': t.destination_location,
            'estimated_fare': str(t.estimated_fare), 'final_fare': str(t.final_fare) if t.final_fare is not None else None,
            'started_at': t.started_at, 'completed_at': t.completed_at,
        } for t in page]
        return Response({'success': True, 'message': 'Trips retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardTripStatisticsView(DashboardBaseView):
    def get(self, request):
        qs = Trip.objects.all()
        return _success('Trip statistics retrieved.', {
            'total': qs.count(),
            'active': qs.filter(status__in=('REQUESTED', 'ACCEPTED', 'ARRIVED', 'IN_PROGRESS')).count(),
            'requested': qs.filter(status='REQUESTED').count(),
            'completed': qs.filter(status='COMPLETED').count(),
            'cancelled': qs.filter(status='CANCELLED').count(),
            'expired': qs.filter(status='EXPIRED').count(),
        })


class DashboardTripDetailView(DashboardBaseView):
    def get(self, request, trip_id):
        t = get_object_or_404(Trip.objects.select_related(
            'passenger__user', 'rider__user', 'motorcycle'
        ).prefetch_related('locations'), trip_id=trip_id)
        latest_location = t.locations.order_by('-recorded_at').first()
        return _success('Trip retrieved.', {
            'id': t.pk, 'trip_id': t.trip_id, 'status': t.status,
            'passenger': {'id': t.passenger.pk, 'passenger_id': t.passenger.passenger_id},
            'rider': {'id': t.rider.pk, 'zugu_id': t.rider.zugu_id} if t.rider else None,
            'motorcycle': {
                'id': t.motorcycle.pk, 'registration_number': t.motorcycle.registration_number,
            } if t.motorcycle else None,
            'pickup_location': t.pickup_location, 'pickup_latitude': t.pickup_latitude,
            'pickup_longitude': t.pickup_longitude,
            'destination_location': t.destination_location,
            'destination_latitude': t.destination_latitude,
            'destination_longitude': t.destination_longitude,
            'estimated_fare': str(t.estimated_fare), 'final_fare': str(t.final_fare) if t.final_fare else None,
            'currency': t.currency, 'started_at': t.started_at, 'completed_at': t.completed_at,
            'latest_location': {
                'latitude': latest_location.latitude, 'longitude': latest_location.longitude,
                'accuracy': latest_location.accuracy, 'recorded_at': latest_location.recorded_at,
            } if latest_location else None,
        })


class DashboardTripActiveView(DashboardBaseView):
    def get(self, request):
        qs = Trip.objects.select_related(
            'passenger__user', 'rider__user', 'motorcycle'
        ).filter(status__in=('ACCEPTED', 'ARRIVED', 'IN_PROGRESS')).order_by('-updated_at')
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': t.pk, 'trip_id': t.trip_id, 'status': t.status,
            'passenger_name': t.passenger.user.get_full_name() or t.passenger.user.username,
            'rider_name': (t.rider.user.get_full_name() or t.rider.user.username) if t.rider else None,
            'motorcycle_registration': t.motorcycle.registration_number if t.motorcycle else None,
            'started_at': t.started_at,
        } for t in page]
        return Response({'success': True, 'message': 'Active trips retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardEmergencyListView(DashboardBaseView):
    def get(self, request):
        qs = EmergencyAlert.objects.select_related(
            'reporter', 'trip', 'assigned_admin'
        ).order_by('-created_at')
        for field in ('status', 'priority', 'category'):
            value = request.query_params.get(field)
            if value:
                qs = qs.filter(**{field: value})
        if request.query_params.get('assigned_admin_id'):
            qs = qs.filter(assigned_admin_id=request.query_params['assigned_admin_id'])
        if request.query_params.get('emergency_reference'):
            qs = qs.filter(emergency_reference__icontains=request.query_params['emergency_reference'])
        qs = _apply_date_filter(qs, 'created_at', request)
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': e.pk, 'emergency_reference': e.emergency_reference,
            'category': e.category, 'status': e.status, 'priority': e.priority,
            'reporter_id': e.reporter_id, 'trip_id': e.trip_id,
            'assigned_admin_id': e.assigned_admin_id, 'triggered_at': e.triggered_at,
            'latitude': e.latitude, 'longitude': e.longitude,
        } for e in page]
        return Response({'success': True, 'message': 'Emergency alerts retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardEmergencyActiveView(DashboardEmergencyListView):
    def get(self, request):
        request.GET = request.GET.copy()
        qs = EmergencyAlert.objects.filter(
            status__in=('ACTIVE', 'ACKNOWLEDGED', 'RESPONDING')
        ).select_related('reporter', 'trip', 'assigned_admin').order_by('-triggered_at')
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': e.pk, 'emergency_reference': e.emergency_reference,
            'category': e.category, 'status': e.status, 'priority': e.priority,
            'assigned_admin_id': e.assigned_admin_id, 'triggered_at': e.triggered_at,
            'latitude': e.latitude, 'longitude': e.longitude,
        } for e in page]
        return Response({'success': True, 'message': 'Active emergencies retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardEmergencyStatisticsView(DashboardBaseView):
    def get(self, request):
        qs = EmergencyAlert.objects.all()
        return _success('Emergency statistics retrieved.', {
            'total': qs.count(), 'active': qs.filter(status='ACTIVE').count(),
            'critical': qs.filter(priority='CRITICAL').count(),
            'acknowledged': qs.filter(status='ACKNOWLEDGED').count(),
            'responding': qs.filter(status='RESPONDING').count(),
            'resolved': qs.filter(status='RESOLVED').count(),
            'false_alarms': qs.filter(status='FALSE_ALARM').count(),
        })


class DashboardEmergencyDetailView(DashboardBaseView):
    def get(self, request, emergency_id):
        e = get_object_or_404(EmergencyAlert.objects.select_related(
            'reporter', 'trip', 'assigned_admin'
        ), pk=emergency_id)
        return _success('Emergency retrieved.', {
            'id': e.pk, 'emergency_reference': e.emergency_reference,
            'category': e.category, 'status': e.status, 'priority': e.priority,
            'description': e.description,
            'cannot_safely_provide_details': e.cannot_safely_provide_details,
            'reporter_id': e.reporter_id, 'trip_id': e.trip_id,
            'assigned_admin_id': e.assigned_admin_id, 'triggered_at': e.triggered_at,
            'acknowledged_at': e.acknowledged_at, 'resolved_at': e.resolved_at,
            'latitude': e.latitude, 'longitude': e.longitude,
            'location_accuracy': e.location_accuracy,
            'resolution_notes': e.resolution_notes,
            'false_alarm_reason': e.false_alarm_reason,
        })


class DashboardEmergencyActionView(DashboardBaseView):
    action = None
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, emergency_id):
        e = get_object_or_404(EmergencyAlert, pk=emergency_id)
        serializer = None
        kwargs = {}
        if self.action == 'FALSE_ALARM':
            serializer = EmergencyActionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            kwargs['reason'] = serializer.validated_data['reason']
        else:
            serializer = EmergencyActionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            kwargs['notes'] = serializer.validated_data['notes']
        previous = e.status
        e = _service_call(transition_emergency, e, request.user, self.action, **kwargs)
        log_admin_action(request.user, action=f'EMERGENCY_{self.action}', target_model='emergency.EmergencyAlert',
                         target_object_id=e.pk, description=f'Emergency status changed to {self.action}.',
                         previous_values={'status': previous}, new_values={'status': e.status}, request=request)
        return _success(f'Emergency marked {self.action.lower().replace("_", " ")}.', {
            'id': e.pk, 'emergency_reference': e.emergency_reference, 'status': e.status,
        })


class DashboardEmergencyAcknowledgeView(DashboardEmergencyActionView):
    action = 'ACKNOWLEDGED'


class DashboardEmergencyRespondView(DashboardEmergencyActionView):
    action = 'RESPONDING'


class DashboardEmergencyResolveView(DashboardEmergencyActionView):
    action = 'RESOLVED'


class DashboardEmergencyFalseAlarmView(DashboardEmergencyActionView):
    action = 'FALSE_ALARM'


class DashboardEmergencyAssignView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, emergency_id):
        e = get_object_or_404(EmergencyAlert, pk=emergency_id)
        serializer = AdminAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignee = get_object_or_404(User, pk=serializer.validated_data['assigned_admin_id'])
        previous = e.assigned_admin_id
        e = _service_call(assign_emergency, e, request.user, assignee)
        log_admin_action(request.user, action='ASSIGN_EMERGENCY', target_model='emergency.EmergencyAlert',
                         target_object_id=e.pk, description='Emergency assigned.',
                         previous_values={'assigned_admin_id': previous},
                         new_values={'assigned_admin_id': assignee.pk}, request=request)
        return _success('Emergency assigned.', {'id': e.pk, 'assigned_admin_id': e.assigned_admin_id})


class DashboardEmergencyLocationsView(DashboardBaseView):
    def get(self, request, emergency_id):
        e = get_object_or_404(EmergencyAlert, pk=emergency_id)
        return _success('Emergency locations retrieved.', EmergencyLocationSerializer(
            e.locations.order_by('-recorded_at'), many=True
        ).data)


class DashboardEmergencyActivityView(DashboardBaseView):
    def get(self, request, emergency_id):
        e = get_object_or_404(EmergencyAlert, pk=emergency_id)
        return _success('Emergency activity retrieved.', EmergencyActivitySerializer(
            e.activities.order_by('-timestamp'), many=True
        ).data)


class DashboardEmergencyContactAttemptsView(DashboardBaseView):
    def get(self, request, emergency_id):
        e = get_object_or_404(EmergencyAlert, pk=emergency_id)
        attempts = e.contact_notifications.values(
            'contact_name', 'contact_relationship', 'notification_channel',
            'delivery_status', 'provider_reference', 'attempt_at', 'delivered_at',
        ).order_by('-attempt_at')
        return _success('Emergency contact attempts retrieved.', list(attempts))


class DashboardIncidentListView(DashboardBaseView):
    def get(self, request):
        qs = Incident.objects.select_related('reported_by', 'assigned_admin').order_by('-created_at')
        status_filter = request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        if request.query_params.get('incident_reference'):
            qs = qs.filter(incident_reference__icontains=request.query_params['incident_reference'])
        qs = _apply_date_filter(qs, 'created_at', request)
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': i.pk, 'incident_reference': i.incident_reference,
            'status': i.status, 'incident_type': i.incident_type,
            'severity': i.severity, 'reported_by_id': i.reported_by_id,
            'assigned_admin_id': i.assigned_admin_id, 'created_at': i.created_at,
        } for i in page]
        return Response({'success': True, 'message': 'Incidents retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardIncidentPendingView(DashboardIncidentListView):
    def get(self, request):
        qs = Incident.objects.filter(status__in=('SUBMITTED', 'UNDER_REVIEW', 'INVESTIGATING', 'AWAITING_INFORMATION'))
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': i.pk, 'incident_reference': i.incident_reference,
            'status': i.status, 'severity': i.severity, 'created_at': i.created_at,
        } for i in page]
        return Response({'success': True, 'message': 'Pending incidents retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardIncidentStatisticsView(DashboardBaseView):
    def get(self, request):
        qs = Incident.objects.all()
        return _success('Incident statistics retrieved.', {
            'total': qs.count(), 'pending': qs.filter(status='SUBMITTED').count(),
            'under_review': qs.filter(status__in=('UNDER_REVIEW', 'INVESTIGATING', 'AWAITING_INFORMATION')).count(),
            'resolved': qs.filter(status='RESOLVED').count(), 'rejected': qs.filter(status='REJECTED').count(),
        })


class DashboardIncidentDetailView(DashboardBaseView):
    def get(self, request, incident_id):
        i = get_object_or_404(Incident.objects.select_related(
            'reported_by', 'assigned_admin', 'trip'
        ), pk=incident_id)
        return _success('Incident retrieved.', {
            'id': i.pk, 'incident_reference': i.incident_reference,
            'status': i.status, 'incident_type': i.incident_type,
            'category': i.category, 'severity': i.severity,
            'description': i.description, 'latitude': i.latitude,
            'longitude': i.longitude, 'assigned_admin_id': i.assigned_admin_id,
            'created_at': i.created_at,
        })


class DashboardIncidentAssignView(DashboardBaseView):
    def post(self, request, incident_id):
        i = get_object_or_404(Incident.objects.select_related('reported_by'), pk=incident_id)
        serializer = IncidentAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignee = get_object_or_404(User, pk=serializer.validated_data['assigned_admin_id'])
        i = _service_call(assign_incident, i, request.user, assignee)
        log_admin_action(request.user, action='ASSIGN_INCIDENT', target_model='incidents.Incident',
                         target_object_id=i.pk, description='Incident assigned.',
                         new_values={'assigned_admin_id': assignee.pk}, request=request)
        return _success('Incident assigned.', {'id': i.pk, 'assigned_admin_id': i.assigned_admin_id})


class DashboardIncidentRequestInfoView(DashboardBaseView):
    def post(self, request, incident_id):
        i = get_object_or_404(Incident, pk=incident_id)
        serializer = IncidentInformationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        _service_call(request_information, i, request.user,
                      serializer.validated_data['request_text'],
                      serializer.validated_data.get('due_at'))
        log_admin_action(request.user, action='REQUEST_INCIDENT_INFORMATION',
                         target_model='incidents.Incident', target_object_id=i.pk,
                         description='Additional incident information requested.', request=request)
        return _success('Information requested.', {'id': i.pk})


class DashboardIncidentResolveView(DashboardBaseView):
    def post(self, request, incident_id):
        i = get_object_or_404(Incident, pk=incident_id)
        serializer = IncidentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        i = _service_call(change_incident_status, i, request.user, 'RESOLVED',
                          resolution_summary=serializer.validated_data['resolution_summary'],
                          reason=serializer.validated_data['reason'])
        log_admin_action(request.user, action='RESOLVE_INCIDENT', target_model='incidents.Incident',
                         target_object_id=i.pk, description='Incident resolved.',
                         new_values={'status': 'RESOLVED'}, request=request)
        return _success('Incident resolved.', {'id': i.pk, 'status': i.status})


class DashboardIncidentRejectView(DashboardBaseView):
    def post(self, request, incident_id):
        i = get_object_or_404(Incident, pk=incident_id)
        serializer = IncidentStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        i = _service_call(change_incident_status, i, request.user, 'REJECTED',
                          reason=serializer.validated_data['reason'])
        log_admin_action(request.user, action='REJECT_INCIDENT', target_model='incidents.Incident',
                         target_object_id=i.pk, description='Incident rejected.',
                         new_values={'status': 'REJECTED'}, request=request)
        return _success('Incident rejected.', {'id': i.pk, 'status': i.status})


class DashboardIncidentCloseView(DashboardBaseView):
    def post(self, request, incident_id):
        i = get_object_or_404(Incident, pk=incident_id)
        i = _service_call(change_incident_status, i, request.user, 'CLOSED',
                          reason=request.data.get('reason', '').strip())
        log_admin_action(request.user, action='CLOSE_INCIDENT', target_model='incidents.Incident',
                         target_object_id=i.pk, description='Incident closed.',
                         new_values={'status': 'CLOSED'}, request=request)
        return _success('Incident closed.', {'id': i.pk, 'status': i.status})


class DashboardIncidentEvidenceReviewView(DashboardBaseView):
    def post(self, request, incident_id, evidence_id):
        evidence = get_object_or_404(IncidentEvidence.objects.select_related('incident'), pk=evidence_id,
                                     incident_id=incident_id)
        serializer = EvidenceReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        evidence = _service_call(review_evidence, evidence, request.user,
                                 serializer.validated_data['decision'],
                                 serializer.validated_data['notes'])
        log_admin_action(request.user, action='REVIEW_INCIDENT_EVIDENCE',
                         target_model='incidents.IncidentEvidence', target_object_id=evidence.pk,
                         description='Incident evidence reviewed.',
                         new_values={'verification_status': evidence.verification_status}, request=request)
        return _success('Evidence reviewed.', {'id': evidence.pk, 'status': evidence.verification_status})


class DashboardIdentificationListView(DashboardBaseView):
    def get(self, request):
        qs = IdentificationProfile.objects.select_related('user').annotate(
            active_reference_count=Count('qr_references', filter=Q(qr_references__is_active=True))
        ).order_by('-created_at')
        if request.query_params.get('identification_type'):
            qs = qs.filter(identification_type=request.query_params['identification_type'])
        if request.query_params.get('search'):
            qs = qs.filter(Q(identification_number__icontains=request.query_params['search'])
                           | Q(user__username__icontains=request.query_params['search']))
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': p.pk, 'identification_number': p.identification_number,
            'identification_type': p.identification_type, 'is_active': p.is_active,
            'active_reference_count': p.active_reference_count,
        } for p in page]
        return Response({'success': True, 'message': 'Identification profiles retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardIdentificationDetailView(DashboardBaseView):
    def get(self, request, profile_id):
        p = get_object_or_404(IdentificationProfile.objects.select_related('user'), pk=profile_id)
        latest_log = IdentificationLog.objects.filter(scanned_identification=p).order_by('-timestamp').first()
        return _success('Identification profile retrieved.', {
            'id': p.pk, 'identification_number': p.identification_number,
            'identification_type': p.identification_type, 'is_active': p.is_active,
            'active_qr_references': p.qr_references.filter(is_active=True).count(),
            'revoked_qr_references': p.qr_references.filter(is_active=False).count(),
            'latest_scan_at': latest_log.timestamp if latest_log else None,
        })


class DashboardIdentificationStatisticsView(DashboardBaseView):
    def get(self, request):
        qs = IdentificationProfile.objects.all()
        return _success('Identification statistics retrieved.', {
            'total_profiles': qs.count(),
            'verified_rider_profiles': qs.filter(
                identification_type='RIDER', user__rider_profile__status='VERIFIED'
            ).count(),
            'verified_passenger_profiles': qs.filter(
                identification_type='PASSENGER',
                user__passenger_profile__verification_history__status='VERIFIED',
            ).distinct().count(),
            'suspended_profiles': qs.filter(is_active=False).count(),
            'revoked_qr_references': QRReference.objects.filter(is_active=False).count(),
        })


class DashboardIdentificationLogsView(DashboardBaseView):
    def get(self, request):
        logs = IdentificationLog.objects.select_related(
            'initiated_by', 'scanned_identification', 'associated_trip'
        ).order_by('-timestamp')
        if request.query_params.get('outcome'):
            logs = logs.filter(outcome=request.query_params['outcome'])
        if request.query_params.get('identification_type'):
            logs = logs.filter(identification_type=request.query_params['identification_type'])
        trip_checks = TripIdentityVerification.objects.select_related(
            'trip', 'verified_user', 'expected_participant'
        ).order_by('-timestamp')
        return _success('Identification logs retrieved.', {
            'logs': [{
                'id': l.pk, 'identification_type': l.identification_type,
                'outcome': l.outcome, 'verification_method': l.verification_method,
                'initiated_by_id': l.initiated_by_id, 'timestamp': l.timestamp,
            } for l in logs[:500]],
            'trip_verifications': [{
                'id': v.pk, 'trip_id': v.trip.trip_id,
                'verification_result': v.verification_result,
                'identity_matches': v.identity_matches, 'timestamp': v.timestamp,
            } for v in trip_checks[:500]],
        })


class DashboardIdentificationRevokeView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request, profile_id):
        p = get_object_or_404(IdentificationProfile.objects.select_related('user'), pk=profile_id)
        serializer = IdentificationRevokeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        revoked = revoke_qr(p, request.user, reason=serializer.validated_data['reason'])
        log_admin_action(request.user, action='REVOKE_QR', target_model='identification.IdentificationProfile',
                         target_object_id=p.pk, description='Identification QR reference revoked.',
                         new_values={'active_reference_count': 0 if revoked else p.qr_references.filter(is_active=True).count()},
                         request=request)
        return _success('QR reference revoked.' if revoked else 'No active QR reference found.',
                        {'id': p.pk, 'revoked': bool(revoked)})


class DashboardNotificationListView(DashboardBaseView):
    def get(self, request):
        qs = Notification.objects.select_related('recipient').order_by('-created_at')
        if request.query_params.get('notification_type'):
            qs = qs.filter(notification_type=request.query_params['notification_type'])
        if request.query_params.get('recipient_id'):
            qs = qs.filter(recipient_id=request.query_params['recipient_id'])
        paginator = DashboardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [{
            'id': n.pk, 'recipient_id': n.recipient_id, 'notification_type': n.notification_type,
            'title': n.title, 'priority': n.priority, 'is_read': n.is_read,
            'created_at': n.created_at,
        } for n in page]
        return Response({'success': True, 'message': 'Notifications retrieved.', 'data': data, 'pagination': {
            'count': paginator.page.paginator.count, 'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(), 'previous': paginator.get_previous_link(),
        }})


class DashboardAnnouncementView(DashboardBaseView):
    throttle_classes = [DashboardSensitiveThrottle]

    def post(self, request):
        serializer = AnnouncementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        audience = serializer.validated_data['audience']
        recipients = User.objects.filter(is_active=True)
        if audience == 'RIDERS':
            recipients = recipients.filter(role='RIDER')
        elif audience == 'PASSENGERS':
            recipients = recipients.filter(role='PASSENGER')
        elif audience == 'ADMINS':
            recipients = recipients.filter(role='ADMIN')
        created = 0
        recipient_ids = recipients.values_list('pk', flat=True).iterator()
        for recipient_id in recipient_ids:
            recipient = User.objects.filter(pk=recipient_id).first()
            if recipient is None:
                continue
            schedule_notification(
                recipient,
                title=serializer.validated_data['title'],
                message=serializer.validated_data['message'],
                notification_type='SYSTEM_ANNOUNCEMENT',
                priority=serializer.validated_data['priority'],
                data={'audience': audience},
                deduplication_key=f'announcement:{timezone.now().strftime("%Y%m%d%H%M%S%f")}:{recipient_id}',
            )
            created += 1
        log_admin_action(request.user, action='CREATE_ANNOUNCEMENT',
                         target_model='notifications.Notification', target_object_id='broadcast',
                         description=f'System announcement created for {audience}.',
                         new_values={'audience': audience, 'recipient_count': created}, request=request)
        return _success('Announcement queued.', {'audience': audience, 'recipient_count': created})


class DashboardNotificationStatisticsView(DashboardBaseView):
    def get(self, request):
        qs = NotificationDelivery.objects.all()
        by_channel = qs.values('channel').annotate(
            sent=Count('pk', filter=Q(status='SENT')),
            failed=Count('pk', filter=Q(status='FAILED')),
            pending=Count('pk', filter=Q(status='PENDING')),
            skipped=Count('pk', filter=Q(status='SKIPPED')),
        )
        return _success('Notification delivery statistics retrieved.', {
            'total_attempts': qs.count(),
            'failed': qs.filter(status='FAILED').count(),
            'by_channel': list(by_channel),
        })


class DashboardAuditLogListView(DashboardBaseView):
    def get(self, request):
        qs = AdminAuditLog.objects.select_related('administrator').order_by('-timestamp')
        if request.query_params.get('administrator'):
            qs = qs.filter(administrator_id=request.query_params['administrator'])
        if request.query_params.get('action'):
            qs = qs.filter(action__icontains=request.query_params['action'])
        if request.query_params.get('target'):
            qs = qs.filter(
                Q(target_model__icontains=request.query_params['target'])
                | Q(target_object_id__icontains=request.query_params['target'])
            )
        start, end = _date_bounds(request)
        if start:
            qs = qs.filter(timestamp__date__gte=start)
        if end:
            qs = qs.filter(timestamp__date__lte=end)
        return _paginated(request, self, qs, AdminAuditLogSerializer, 'Audit logs retrieved.')


class DashboardAnalyticsView(DashboardBaseView):
    def get(self, request):
        start, end = _date_bounds(request)
        today = timezone.localdate()
        if not start:
            start = today.replace(day=1)
        if not end:
            end = today
        def filtered(qs, field):
            return qs.filter(**{f'{field}__date__gte': start, f'{field}__date__lte': end})

        trips = filtered(Trip.objects.all(), 'requested_at')
        completed = trips.filter(status='COMPLETED').count()
        cancelled = trips.filter(status='CANCELLED').count()
        trip_total = trips.count()
        user_counts = filtered(User.objects.all(), 'created_at').aggregate(total=Count('pk'))
        rider_profile_count = filtered(RiderProfile.objects.all(), 'registration_date').aggregate(total=Count('pk'))
        passenger_profile_count = filtered(PassengerProfile.objects.all(), 'created_at').aggregate(total=Count('pk'))
        emergency_count = filtered(EmergencyAlert.objects.all(), 'triggered_at').aggregate(total=Count('pk'))
        incident_count = filtered(Incident.objects.all(), 'created_at').aggregate(total=Count('pk'))
        notification_deliveries = NotificationDelivery.objects.filter(
            created_at__date__gte=start,
            created_at__date__lte=end,
        )
        district_stats = list(
            RiderProfile.objects.exclude(district='')
            .values('district')
            .annotate(riders=Count('pk'))
            .order_by('-riders')[:50]
        )
        district_stats += list(
            PassengerProfile.objects.exclude(district='')
            .values('district')
            .annotate(passengers=Count('pk'))
            .order_by('-passengers')[:50]
        )
        return _success('Dashboard analytics retrieved.', {
            'start_date': start, 'end_date': end,
            'user_registrations': user_counts['total'],
            'rider_verification_profiles': rider_profile_count['total'],
            'passenger_registrations': passenger_profile_count['total'],
            'trip_activity': trip_total,
            'trip_completion_rate': round(completed / trip_total, 4) if trip_total else 0,
            'trip_cancellation_rate': round(cancelled / trip_total, 4) if trip_total else 0,
            'emergencies': emergency_count['total'],
            'incidents': incident_count['total'],
            'notification_delivery': {
                'sent': notification_deliveries.filter(status='SENT').count(),
                'failed': notification_deliveries.filter(status='FAILED').count(),
                'pending': notification_deliveries.filter(status='PENDING').count(),
            },
            'district_statistics': district_stats,
        })


def _csv_stream(queryset, fieldnames, row_builder, filename):
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction='ignore')
    writer.writeheader()
    yield_header = buffer.getvalue()
    buffer.seek(0)
    buffer.truncate(0)
    def generate():
        yield yield_header
        for obj in queryset.iterator(chunk_size=500):
            buffer.seek(0)
            buffer.truncate(0)
            writer.writerow(row_builder(obj))
            yield buffer.getvalue()
    response = StreamingHttpResponse(generate(), content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


class DashboardUserReportView(DashboardBaseView):
    def get(self, request):
        qs = _apply_date_filter(User.objects.all(), 'created_at', request).order_by('pk')
        return _csv_stream(
            qs,
            ('id', 'username', 'role', 'is_active', 'is_verified', 'created_at'),
            lambda u: {
                'id': u.pk, 'username': u.username, 'role': u.role,
                'is_active': u.is_active, 'is_verified': u.is_verified,
                'created_at': u.created_at.isoformat(),
            },
            'zugu-users.csv',
        )


class DashboardRiderReportView(DashboardBaseView):
    def get(self, request):
        qs = _apply_date_filter(
            RiderProfile.objects.select_related('user').all(),
            'registration_date',
            request,
        ).order_by('pk')
        return _csv_stream(
            qs,
            ('id', 'zugu_id', 'username', 'district', 'status', 'account_status'),
            lambda r: {
                'id': r.pk, 'zugu_id': r.zugu_id or '',
                'username': r.user.username, 'district': r.district,
                'status': r.status, 'account_status': r.account_status,
            },
            'zugu-riders.csv',
        )


class DashboardTripReportView(DashboardBaseView):
    def get(self, request):
        qs = _apply_date_filter(
            Trip.objects.select_related('passenger', 'rider').all(),
            'requested_at',
            request,
        ).order_by('pk')
        return _csv_stream(
            qs,
            ('trip_id', 'status', 'pickup_location', 'destination_location',
             'estimated_fare', 'currency', 'requested_at', 'completed_at'),
            lambda t: {
                'trip_id': t.trip_id, 'status': t.status,
                'pickup_location': t.pickup_location,
                'destination_location': t.destination_location,
                'estimated_fare': str(t.estimated_fare),
                'currency': t.currency,
                'requested_at': t.requested_at.isoformat(),
                'completed_at': t.completed_at.isoformat() if t.completed_at else '',
            },
            'zugu-trips.csv',
        )


class DashboardIncidentReportView(DashboardBaseView):
    def get(self, request):
        qs = _apply_date_filter(Incident.objects.all(), 'created_at', request).order_by('pk')
        return _csv_stream(
            qs,
            ('incident_reference', 'status', 'incident_type', 'severity', 'created_at'),
            lambda i: {
                'incident_reference': i.incident_reference or '',
                'status': i.status, 'incident_type': i.incident_type,
                'severity': i.severity, 'created_at': i.created_at.isoformat(),
            },
            'zugu-incidents.csv',
        )


class DashboardEmergencyReportView(DashboardBaseView):
    def get(self, request):
        qs = _apply_date_filter(EmergencyAlert.objects.all(), 'triggered_at', request).order_by('pk')
        return _csv_stream(
            qs,
            ('emergency_reference', 'category', 'status', 'priority', 'triggered_at'),
            lambda e: {
                'emergency_reference': e.emergency_reference or '',
                'category': e.category, 'status': e.status,
                'priority': e.priority, 'triggered_at': e.triggered_at.isoformat(),
            },
            'zugu-emergencies.csv',
        )
