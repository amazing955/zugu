from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .models import EmergencyAlert
from .permissions import IsEmergencyAdministrator
from .serializers import (
    AdminEmergencyActivitySerializer,
    AdminEmergencyEnvelopeSerializer,
    AdminEmergencyAlertSerializer,
    AdminEmergencyListEnvelopeSerializer,
    EmergencyActivityListEnvelopeSerializer,
    EmergencyActivitySerializer,
    EmergencyAlertSerializer,
    EmergencyAssignSerializer,
    EmergencyEnvelopeSerializer,
    EmergencyFalseAlarmSerializer,
    EmergencyListEnvelopeSerializer,
    EmergencyLocationCreateSerializer,
    EmergencyLocationEnvelopeSerializer,
    EmergencyLocationListEnvelopeSerializer,
    EmergencyLocationSerializer,
    EmergencyParticipantAlertSerializer,
    EmergencyStatisticsEnvelopeSerializer,
    EmergencyStatusActionSerializer,
    EmergencyTriggerSerializer,
)
from .services.emergency_service import (
    assign_emergency,
    can_access_emergency,
    record_emergency_location,
    transition_emergency,
    trigger_emergency,
)

User = get_user_model()

#suppress pylint warning about too many instance attributes in this file
# pylint: disable=too-many-instance-attributes
def _success(message, data, status_code=status.HTTP_200_OK):
    return Response({'success': True, 'message': message, 'data': data}, status=status_code)

#service call wrapper to handle exceptions and convert them to DRF exceptions
# pylint: disable=too-many-branches
def _service_call(callable_, *args, **kwargs):
    try:
        return callable_(*args, **kwargs)
    except DjangoValidationError as exc:
        if hasattr(exc, 'message_dict'):
            raise ValidationError(exc.message_dict) from exc
        raise ValidationError(exc.messages) from exc
    except PermissionError as exc:
        raise PermissionDenied(str(exc)) from exc

#emergency pagination and throttling classes
# pylint: disable=too-many-instance-attributes
class EmergencyPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class EmergencyTriggerThrottle(UserRateThrottle):
    rate = '10/hour'


class EmergencyLocationThrottle(UserRateThrottle):
    rate = '60/minute'


def _visible_alert(request, emergency_id):
    queryset = EmergencyAlert.objects.select_related(
        'reporter', 'trip__passenger__user', 'trip__rider__user', 'assigned_admin',
    )
    emergency = get_object_or_404(queryset, pk=emergency_id)
    if not can_access_emergency(request.user, emergency):
        raise NotFound('Emergency alert not found.')
    return emergency


def _alert_serializer(request, emergency):
    if request.user.is_staff or request.user.is_superuser:
        return AdminEmergencyAlertSerializer
    if emergency.reporter_id == request.user.pk:
        return EmergencyAlertSerializer
    return EmergencyParticipantAlertSerializer


def _paginated_list(view, request, queryset, serializer_class, message):
    paginator = EmergencyPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    return Response({
        'success': True,
        'message': message,
        'data': serializer_class(page, many=True).data,
        'pagination': {
            'count': paginator.page.paginator.count,
            'page': paginator.page.number,
            'pages': paginator.page.paginator.num_pages,
            'next': paginator.get_next_link(),
            'previous': paginator.get_previous_link(),
        },
    })


class EmergencyTriggerView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [EmergencyTriggerThrottle]

    @extend_schema(
        operation_id='emergency_trigger',
        summary='Trigger an emergency alert as the authenticated rider or passenger',
        request=EmergencyTriggerSerializer,
        parameters=[
            OpenApiParameter(
                name='Idempotency-Key',
                type=OpenApiTypes.STR,
                location=OpenApiParameter.HEADER,
                required=False,
                description='Optional client-generated key used to safely retry this SOS request.',
            ),
        ],
        responses={201: EmergencyEnvelopeSerializer, 200: EmergencyEnvelopeSerializer, 400: None, 401: None},
    )
    def post(self, request):
        serializer = EmergencyTriggerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        emergency, created = _service_call(
            trigger_emergency,
            request.user,
            serializer.validated_data,
            request.headers.get('Idempotency-Key'),
        )
        return _success(
            'Emergency alert triggered.' if created else 'Existing emergency alert returned.',
            EmergencyAlertSerializer(emergency).data,
            status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class MyEmergencyAlertsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='emergency_my_alerts',
        summary='List emergency alerts reported by the authenticated user',
        parameters=[
            OpenApiParameter('page', int, OpenApiParameter.QUERY),
            OpenApiParameter('page_size', int, OpenApiParameter.QUERY),
        ],
        responses=EmergencyListEnvelopeSerializer,
    )
    def get(self, request):
        queryset = EmergencyAlert.objects.filter(reporter=request.user).select_related('trip')
        return _paginated_list(
            self, request, queryset, EmergencyAlertSerializer,
            'Your emergency alerts were retrieved.',
        )


class EmergencyDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(operation_id='emergency_retrieve', summary='Retrieve an authorized emergency alert', responses=EmergencyEnvelopeSerializer)
    def get(self, request, emergency_id):
        emergency = _visible_alert(request, emergency_id)
        serializer = _alert_serializer(request, emergency)
        return _success('Emergency alert retrieved.', serializer(emergency).data)


class EmergencyCancelView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='emergency_cancel',
        summary='Cancel an active emergency alert reported by the authenticated user',
        request=EmergencyStatusActionSerializer,
        responses=EmergencyEnvelopeSerializer,
    )
    def post(self, request, emergency_id):
        emergency = _visible_alert(request, emergency_id)
        serializer = EmergencyStatusActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        emergency = _service_call(
            transition_emergency, emergency, request.user, 'CANCELLED',
            notes=serializer.validated_data['notes'],
        )
        return _success('Emergency alert cancelled.', EmergencyAlertSerializer(emergency).data)


class EmergencyLocationView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [EmergencyLocationThrottle]

    @extend_schema(
        operation_id='emergency_location_update',
        summary='Submit a new GPS location for an active emergency',
        request=EmergencyLocationCreateSerializer,
        responses={201: EmergencyLocationEnvelopeSerializer, 400: None, 403: None},
    )
    def post(self, request, emergency_id):
        emergency = _visible_alert(request, emergency_id)
        serializer = EmergencyLocationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        update = _service_call(record_emergency_location, emergency, request.user, serializer.validated_data)
        return _success(
            'Emergency location recorded.',
            EmergencyLocationSerializer(update).data,
            status.HTTP_201_CREATED,
        )


class EmergencyLocationsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='emergency_location_history',
        summary='Retrieve location history for an authorized emergency participant',
        parameters=[
            OpenApiParameter('page', int, OpenApiParameter.QUERY),
            OpenApiParameter('page_size', int, OpenApiParameter.QUERY),
        ],
        responses=EmergencyLocationListEnvelopeSerializer,
    )
    def get(self, request, emergency_id):
        emergency = _visible_alert(request, emergency_id)
        locations = emergency.locations.order_by('recorded_at', 'pk')
        return _paginated_list(
            self, request, locations, EmergencyLocationSerializer,
            'Emergency locations retrieved.',
        )


class EmergencyActivityView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='emergency_activity_history',
        summary='Retrieve audit activity for an authorized emergency participant',
        parameters=[
            OpenApiParameter('page', int, OpenApiParameter.QUERY),
            OpenApiParameter('page_size', int, OpenApiParameter.QUERY),
        ],
        responses=EmergencyActivityListEnvelopeSerializer,
    )
    def get(self, request, emergency_id):
        emergency = _visible_alert(request, emergency_id)
        activities = emergency.activities.order_by('timestamp', 'pk')
        serializer = (
            AdminEmergencyActivitySerializer
            if request.user.is_staff or request.user.is_superuser
            else EmergencyActivitySerializer
        )
        return _paginated_list(
            self, request, activities, serializer, 'Emergency activity retrieved.',
        )


def _admin_alert_queryset(request, *, active_only=False):
    queryset = EmergencyAlert.objects.select_related(
        'reporter', 'trip__passenger__user', 'trip__rider__user', 'assigned_admin',
    )
    params = request.query_params
    if active_only:
        queryset = queryset.filter(status__in=('ACTIVE', 'ACKNOWLEDGED', 'RESPONDING'))
    for field in ('status', 'priority', 'category'):
        value = params.get(field)
        if value:
            allowed = {choice[0] for choice in getattr(EmergencyAlert, f'{field.upper()}_CHOICES')}
            if value not in allowed:
                raise ValidationError({field: 'Invalid filter value.'})
            queryset = queryset.filter(**{field: value})
    assigned_id = params.get('assigned_admin_id')
    if assigned_id:
        if not assigned_id.isdecimal():
            raise ValidationError({'assigned_admin_id': 'Must be a valid user ID.'})
        queryset = queryset.filter(assigned_admin_id=int(assigned_id))
    reporter_id = params.get('reporter_id')
    if reporter_id:
        if not reporter_id.isdecimal():
            raise ValidationError({'reporter_id': 'Must be a valid user ID.'})
        queryset = queryset.filter(reporter_id=int(reporter_id))
    rider_id = params.get('rider_id')
    if rider_id:
        if not rider_id.isdecimal():
            raise ValidationError({'rider_id': 'Must be a valid rider profile ID.'})
        queryset = queryset.filter(reporter__rider_profile__pk=int(rider_id))
    passenger_id = params.get('passenger_id')
    if passenger_id:
        if not passenger_id.isdecimal():
            raise ValidationError({'passenger_id': 'Must be a valid passenger profile ID.'})
        queryset = queryset.filter(reporter__passenger_profile__pk=int(passenger_id))
    reference = params.get('emergency_reference')
    if reference:
        queryset = queryset.filter(emergency_reference__iexact=reference)
    for parameter, lookup in (('start_date', 'created_at__date__gte'), ('end_date', 'created_at__date__lte')):
        raw = params.get(parameter)
        if raw:
            parsed = parse_date(raw)
            if parsed is None:
                raise ValidationError({parameter: 'Use an ISO date (YYYY-MM-DD).'})
            queryset = queryset.filter(**{lookup: parsed})
    return queryset.order_by('-created_at')


class AdminEmergencyAlertsView(APIView):
    permission_classes = [IsAuthenticated, IsEmergencyAdministrator]

    @extend_schema(
        operation_id='emergency_admin_alerts',
        summary='List and filter emergency alerts',
        parameters=[
            OpenApiParameter('status', str, OpenApiParameter.QUERY),
            OpenApiParameter('priority', str, OpenApiParameter.QUERY),
            OpenApiParameter('category', str, OpenApiParameter.QUERY),
            OpenApiParameter('start_date', str, OpenApiParameter.QUERY),
            OpenApiParameter('end_date', str, OpenApiParameter.QUERY),
            OpenApiParameter('assigned_admin_id', int, OpenApiParameter.QUERY),
            OpenApiParameter('rider_id', int, OpenApiParameter.QUERY),
            OpenApiParameter('passenger_id', int, OpenApiParameter.QUERY),
            OpenApiParameter('emergency_reference', str, OpenApiParameter.QUERY),
            OpenApiParameter('page', int, OpenApiParameter.QUERY),
            OpenApiParameter('page_size', int, OpenApiParameter.QUERY),
        ],
        responses=AdminEmergencyListEnvelopeSerializer,
    )
    def get(self, request):
        return _paginated_list(
            self,
            request,
            _admin_alert_queryset(request),
            AdminEmergencyAlertSerializer,
            'Emergency alerts retrieved.',
        )


class AdminEmergencyActiveView(AdminEmergencyAlertsView):
    @extend_schema(
        operation_id='emergency_admin_active',
        summary='List active, acknowledged, and responding emergencies',
        responses=AdminEmergencyListEnvelopeSerializer,
    )
    def get(self, request):
        return _paginated_list(
            self,
            request,
            _admin_alert_queryset(request, active_only=True),
            AdminEmergencyAlertSerializer,
            'Active emergency alerts retrieved.',
        )


class AdminEmergencyDetailView(APIView):
    permission_classes = [IsAuthenticated, IsEmergencyAdministrator]

    @extend_schema(operation_id='emergency_admin_retrieve', summary='Retrieve full emergency details', responses=AdminEmergencyEnvelopeSerializer)
    def get(self, request, emergency_id):
        emergency = get_object_or_404(
            EmergencyAlert.objects.select_related('reporter', 'trip', 'assigned_admin'),
            pk=emergency_id,
        )
        return _success('Emergency alert retrieved.', AdminEmergencyAlertSerializer(emergency).data)


class AdminEmergencyActionView(APIView):
    permission_classes = [IsAuthenticated, IsEmergencyAdministrator]
    action = None

    def post(self, request, emergency_id):
        emergency = get_object_or_404(EmergencyAlert, pk=emergency_id)
        if self.action == 'FALSE_ALARM':
            serializer = EmergencyFalseAlarmSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            emergency = _service_call(
                transition_emergency,
                emergency,
                request.user,
                self.action,
                reason=serializer.validated_data['reason'],
            )
        else:
            serializer = EmergencyStatusActionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            emergency = _service_call(
                transition_emergency,
                emergency,
                request.user,
                self.action,
                notes=serializer.validated_data['notes'],
            )
        return _success(
            f'Emergency marked {self.action.lower().replace("_", " ")}.',
            AdminEmergencyAlertSerializer(emergency).data,
        )


class AdminEmergencyAcknowledgeView(AdminEmergencyActionView):
    action = 'ACKNOWLEDGED'

    @extend_schema(
        operation_id='emergency_admin_acknowledge',
        summary='Acknowledge an active emergency',
        request=EmergencyStatusActionSerializer,
        responses=AdminEmergencyEnvelopeSerializer,
    )
    def post(self, request, emergency_id):
        return super().post(request, emergency_id)


class AdminEmergencyRespondView(AdminEmergencyActionView):
    action = 'RESPONDING'

    @extend_schema(
        operation_id='emergency_admin_respond',
        summary='Mark an acknowledged emergency as being responded to',
        request=EmergencyStatusActionSerializer,
        responses=AdminEmergencyEnvelopeSerializer,
    )
    def post(self, request, emergency_id):
        return super().post(request, emergency_id)


class AdminEmergencyResolveView(AdminEmergencyActionView):
    action = 'RESOLVED'

    @extend_schema(
        operation_id='emergency_admin_resolve',
        summary='Resolve an emergency with required resolution notes',
        request=EmergencyStatusActionSerializer,
        responses=AdminEmergencyEnvelopeSerializer,
    )
    def post(self, request, emergency_id):
        return super().post(request, emergency_id)


class AdminEmergencyFalseAlarmView(AdminEmergencyActionView):
    action = 'FALSE_ALARM'

    @extend_schema(
        operation_id='emergency_admin_false_alarm',
        summary='Mark an emergency as a false alarm with a required reason',
        request=EmergencyFalseAlarmSerializer,
        responses=AdminEmergencyEnvelopeSerializer,
    )
    def post(self, request, emergency_id):
        return super().post(request, emergency_id)


class AdminEmergencyAssignView(APIView):
    permission_classes = [IsAuthenticated, IsEmergencyAdministrator]

    @extend_schema(
        operation_id='emergency_admin_assign',
        summary='Assign an active emergency to an administrator',
        request=EmergencyAssignSerializer,
        responses=AdminEmergencyEnvelopeSerializer,
    )
    def post(self, request, emergency_id):
        emergency = get_object_or_404(EmergencyAlert, pk=emergency_id)
        serializer = EmergencyAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignee = get_object_or_404(User, pk=serializer.validated_data['assigned_admin_id'])
        emergency = _service_call(assign_emergency, emergency, request.user, assignee)
        return _success('Emergency assigned.', AdminEmergencyAlertSerializer(emergency).data)


class AdminEmergencyStatisticsView(APIView):
    permission_classes = [IsAuthenticated, IsEmergencyAdministrator]

    @extend_schema(
        operation_id='emergency_admin_statistics',
        summary='Retrieve emergency totals grouped by lifecycle status',
        responses=EmergencyStatisticsEnvelopeSerializer,
    )
    def get(self, request):
        counts = {
            row['status']: row['count']
            for row in EmergencyAlert.objects.values('status').annotate(count=Count('pk'))
        }
        data = {
            'total': sum(counts.values()),
            'active': counts.get('ACTIVE', 0),
            'acknowledged': counts.get('ACKNOWLEDGED', 0),
            'responding': counts.get('RESPONDING', 0),
            'resolved': counts.get('RESOLVED', 0),
            'false_alarm': counts.get('FALSE_ALARM', 0),
            'cancelled': counts.get('CANCELLED', 0),
        }
        return _success('Emergency statistics retrieved.', data)
