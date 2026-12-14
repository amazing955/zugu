from datetime import datetime, time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .models import (
    Incident,
    IncidentEvidence,
    IncidentStatusHistory,
)
from .permissions import IsIncidentAdministrator
from .serializers import (
    AdminIncidentEvidenceSerializer,
    AdminIncidentSerializer,
    AdminIncidentListResponseSerializer,
    AdminIncidentResponseSerializer,
    AdminIncidentStatusHistorySerializer,
    AssignIncidentSerializer,
    EvidenceReviewSerializer,
    IncidentActivitySerializer,
    IncidentActivitiesResponseSerializer,
    IncidentCreateSerializer,
    IncidentEvidenceSerializer,
    IncidentEvidenceListResponseSerializer,
    IncidentEvidenceResponseSerializer,
    IncidentEvidenceUploadSerializer,
    IncidentHistoryResponseSerializer,
    IncidentInformationRequestSerializer,
    IncidentListResponseSerializer,
    InformationRequestResponseSerializer,
    InformationRequestsResponseSerializer,
    IncidentRejectionSerializer,
    IncidentResolutionSerializer,
    IncidentResponseSerializer,
    IncidentSerializer,
    IncidentStatisticsResponseSerializer,
    IncidentStatusChangeSerializer,
    IncidentStatusHistorySerializer,
    IncidentUpdateSerializer,
    InformationRequestCreateSerializer,
    InformationResponseSerializer,
)
from .services import (
    add_evidence,
    assign_incident,
    change_incident_status,
    request_information,
    respond_to_information_request,
    review_evidence,
    submit_incident,
)

User = get_user_model()


def _service_call(callable_, *args, **kwargs):
    try:
        return callable_(*args, **kwargs)
    except DjangoValidationError as exc:
        if hasattr(exc, 'message_dict'):
            raise ValidationError(exc.message_dict) from exc
        raise ValidationError(exc.messages) from exc


def _success(message, data, status_code=status.HTTP_200_OK):
    return Response({'success': True, 'message': message, 'data': data}, status=status_code)


class IncidentPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class IncidentSubmissionThrottle(UserRateThrottle):
    rate = '10/hour'


class IncidentEvidenceThrottle(UserRateThrottle):
    rate = '30/hour'


class IncidentCreateView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [IncidentSubmissionThrottle]

    @extend_schema(
        operation_id='incidents_create',
        summary='Report an incident',
        request=IncidentCreateSerializer,
        responses={201: IncidentResponseSerializer, 400: None, 401: None},
    )
    def post(self, request):
        serializer = IncidentCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        incident = _service_call(submit_incident, request.user, serializer.validated_data)
        return _success('Incident submitted for review.', IncidentSerializer(incident).data, status.HTTP_201_CREATED)


class MyIncidentsView(generics.ListAPIView):
    serializer_class = IncidentSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = IncidentPagination

    def get_queryset(self):
        return Incident.objects.filter(reported_by=self.request.user).select_related('trip').order_by('-created_at')

    @extend_schema(
        operation_id='incidents_my_list',
        summary='List incidents reported by the authenticated user',
        parameters=[
            OpenApiParameter('page', int, OpenApiParameter.QUERY),
            OpenApiParameter('page_size', int, OpenApiParameter.QUERY),
        ],
        responses={200: IncidentListResponseSerializer},
    )
    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        return Response({
            'success': True,
            'message': 'Your incident reports were retrieved.',
            'data': self.get_serializer(page, many=True).data,
            'pagination': {
                'count': self.paginator.page.paginator.count,
                'page': self.paginator.page.number,
                'pages': self.paginator.page.paginator.num_pages,
                'next': self.paginator.get_next_link(),
                'previous': self.paginator.get_previous_link(),
            },
        })


def _visible_incident(request, incident_id):
    queryset = Incident.objects.select_related(
        'reported_by', 'reported_rider__user', 'reported_passenger__user',
        'assigned_admin', 'trip',
    )
    if not (request.user.is_staff or request.user.is_superuser):
        queryset = queryset.filter(reported_by=request.user)
    return get_object_or_404(queryset, pk=incident_id)


class IncidentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(operation_id='incidents_retrieve', summary='Retrieve an owned incident report', responses=IncidentResponseSerializer)
    def get(self, request, incident_id):
        incident = _visible_incident(request, incident_id)
        serializer = AdminIncidentSerializer if request.user.is_staff or request.user.is_superuser else IncidentSerializer
        return _success('Incident report retrieved.', serializer(incident).data)

    @extend_schema(
        operation_id='incidents_update',
        summary='Update a report before administrator review',
        request=IncidentUpdateSerializer,
        responses=IncidentResponseSerializer,
    )
    def patch(self, request, incident_id):
        incident = get_object_or_404(Incident.objects.filter(reported_by=request.user), pk=incident_id)
        if incident.status != 'SUBMITTED':
            raise ValidationError('Incident details can only be edited before administrator review.')
        serializer = IncidentUpdateSerializer(incident, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        incident = serializer.save()
        return _success('Incident report updated.', IncidentSerializer(incident).data)


class IncidentEvidenceView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [IncidentEvidenceThrottle]

    @extend_schema(
        operation_id='incidents_evidence_list',
        summary='List authorized evidence metadata',
        responses=IncidentEvidenceListResponseSerializer,
    )
    def get(self, request, incident_id):
        incident = _visible_incident(request, incident_id)
        evidence = incident.evidence.select_related('uploaded_by').all()
        serializer = (
            AdminIncidentEvidenceSerializer
            if request.user.is_staff or request.user.is_superuser
            else IncidentEvidenceSerializer
        )
        return _success('Incident evidence retrieved.', serializer(evidence, many=True).data)

    @extend_schema(
        operation_id='incidents_evidence_upload',
        summary='Upload private incident evidence',
        request=IncidentEvidenceUploadSerializer,
        responses={201: IncidentEvidenceResponseSerializer, 400: None},
    )
    def post(self, request, incident_id):
        incident = _visible_incident(request, incident_id)
        is_admin = request.user.is_staff or request.user.is_superuser
        if not is_admin and incident.status in {'RESOLVED', 'REJECTED', 'CLOSED'}:
            raise ValidationError('Evidence cannot be added to a finalized incident.')
        serializer = IncidentEvidenceUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        information_request = None
        request_id = serializer.validated_data.get('information_request_id')
        if request_id:
            information_request = get_object_or_404(
                incident.information_requests.filter(responded_at__isnull=True),
                pk=request_id,
            )
            if incident.status != 'AWAITING_INFORMATION':
                raise ValidationError('The incident is not awaiting additional information.')
            if not is_admin and incident.reported_by_id != request.user.pk:
                raise ValidationError('Only the incident reporter may respond to an information request.')
        evidence_type, content_type, extension = serializer.validated_file_metadata()
        uploaded_file = serializer.validated_data['file']
        uploaded_file.name = f'evidence.{extension.lstrip(".")}'
        evidence = _service_call(
            add_evidence,
            incident,
            request.user,
            uploaded_file,
            evidence_type=evidence_type,
            content_type=content_type,
            description=serializer.validated_data['description'],
            information_request=information_request,
        )
        return _success('Evidence uploaded for review.', IncidentEvidenceSerializer(evidence).data, status.HTTP_201_CREATED)


class IncidentEvidenceDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='incidents_evidence_download',
        summary='Download authorized private evidence',
        responses={200: OpenApiTypes.BINARY},
    )
    def get(self, request, evidence_id):
        queryset = IncidentEvidence.objects.select_related('incident')
        if not (request.user.is_staff or request.user.is_superuser):
            queryset = queryset.filter(incident__reported_by=request.user)
        evidence = get_object_or_404(queryset, pk=evidence_id)
        if not evidence.file:
            raise NotFound('The evidence file is unavailable.')
        try:
            response = FileResponse(
                evidence.file.open('rb'),
                content_type=evidence.content_type,
                as_attachment=True,
                filename=f'evidence-{evidence.pk}.{evidence.file.name.rsplit(".", 1)[-1]}',
            )
        except FileNotFoundError as exc:
            raise NotFound('The evidence file is unavailable.') from exc
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response


class IncidentInformationRequestsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='incidents_information_requests_list',
        summary='List information requests for an owned incident',
        responses=InformationRequestsResponseSerializer,
    )
    def get(self, request, incident_id):
        incident = _visible_incident(request, incident_id)
        records = incident.information_requests.select_related('requested_by')
        return _success('Incident information requests retrieved.', IncidentInformationRequestSerializer(records, many=True).data)


class IncidentInformationResponseView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='incidents_information_respond',
        summary='Respond to an information request',
        request=InformationResponseSerializer,
        responses=InformationRequestResponseSerializer,
    )
    def post(self, request, incident_id, request_id):
        incident = get_object_or_404(Incident.objects.filter(reported_by=request.user), pk=incident_id)
        information_request = get_object_or_404(
            incident.information_requests.filter(responded_at__isnull=True),
            pk=request_id,
        )
        serializer = InformationResponseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        information_request = _service_call(
            respond_to_information_request,
            incident,
            information_request,
            request.user,
            serializer.validated_data['response_text'],
        )
        return _success('Your response was submitted.', IncidentInformationRequestSerializer(information_request).data)


class IncidentHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='incidents_history_list',
        summary='List status history for an owned incident',
        responses=IncidentHistoryResponseSerializer,
    )
    def get(self, request, incident_id):
        incident = _visible_incident(request, incident_id)
        serializer = (
            AdminIncidentStatusHistorySerializer
            if request.user.is_staff or request.user.is_superuser
            else IncidentStatusHistorySerializer
        )
        return _success('Incident status history retrieved.', serializer(incident.status_history.all(), many=True).data)


class IncidentActivitiesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='incidents_activities_list',
        summary='List non-confidential activity for an owned incident',
        responses=IncidentActivitiesResponseSerializer,
    )
    def get(self, request, incident_id):
        incident = _visible_incident(request, incident_id)
        activities = incident.activities.all()
        if not (request.user.is_staff or request.user.is_superuser):
            activities = activities.filter(is_internal=False)
        return _success('Incident activities retrieved.', IncidentActivitySerializer(activities, many=True).data)


class AdminIncidentListView(generics.ListAPIView):
    serializer_class = AdminIncidentSerializer
    permission_classes = [IsIncidentAdministrator]
    pagination_class = IncidentPagination

    def get_queryset(self):
        queryset = Incident.objects.select_related(
            'reported_by', 'reported_rider__user', 'reported_passenger__user', 'assigned_admin', 'trip',
        )
        params = self.request.query_params
        allowed_filters = ('incident_type', 'severity', 'status', 'reporter_role')
        for field in allowed_filters:
            value = params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        date_from = params.get('date_from')
        date_to = params.get('date_to')
        if date_from:
            parsed = parse_date(date_from)
            if parsed is None:
                raise ValidationError({'date_from': 'Use YYYY-MM-DD.'})
            queryset = queryset.filter(incident_at__gte=timezone.make_aware(datetime.combine(parsed, time.min)))
        if date_to:
            parsed = parse_date(date_to)
            if parsed is None:
                raise ValidationError({'date_to': 'Use YYYY-MM-DD.'})
            queryset = queryset.filter(incident_at__lte=timezone.make_aware(datetime.combine(parsed, time.max)))
        search = params.get('search', '').strip()
        if search:
            queryset = queryset.filter(
                Q(incident_reference__icontains=search)
                | Q(reported_by__username__icontains=search)
                | Q(reported_rider__user__username__icontains=search)
                | Q(reported_passenger__user__username__icontains=search)
                | Q(location_description__icontains=search)
                | Q(reported_by__rider_profile__district__icontains=search)
                | Q(reported_by__passenger_profile__district__icontains=search)
                | Q(reported_rider__district__icontains=search)
                | Q(reported_passenger__district__icontains=search)
            )
        return queryset.order_by('-created_at')

    @extend_schema(
        operation_id='incidents_admin_list',
        summary='List and filter incidents for administrators',
        parameters=[
            OpenApiParameter('incident_type', str, OpenApiParameter.QUERY),
            OpenApiParameter('severity', str, OpenApiParameter.QUERY),
            OpenApiParameter('status', str, OpenApiParameter.QUERY),
            OpenApiParameter('reporter_role', str, OpenApiParameter.QUERY),
            OpenApiParameter('date_from', OpenApiTypes.DATE, OpenApiParameter.QUERY),
            OpenApiParameter('date_to', OpenApiTypes.DATE, OpenApiParameter.QUERY),
            OpenApiParameter('search', str, OpenApiParameter.QUERY),
            OpenApiParameter('page', int, OpenApiParameter.QUERY),
            OpenApiParameter('page_size', int, OpenApiParameter.QUERY),
        ],
        responses={200: AdminIncidentListResponseSerializer},
    )
    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        return Response({
            'success': True,
            'message': 'Incidents retrieved.',
            'data': AdminIncidentSerializer(page, many=True).data,
            'pagination': {
                'count': self.paginator.page.paginator.count,
                'page': self.paginator.page.number,
                'pages': self.paginator.page.paginator.num_pages,
                'next': self.paginator.get_next_link(),
                'previous': self.paginator.get_previous_link(),
            },
        })


class AdminIncidentStatisticsView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_statistics',
        summary='Retrieve aggregated incident statistics',
        responses=IncidentStatisticsResponseSerializer,
    )
    def get(self, request):
        queryset = Incident.objects.all()
        totals = queryset.aggregate(
            total=Count('id'),
            newly_submitted=Count('id', filter=Q(status='SUBMITTED')),
            under_review=Count('id', filter=Q(status='UNDER_REVIEW')),
            investigating=Count('id', filter=Q(status='INVESTIGATING')),
            resolved=Count('id', filter=Q(status='RESOLVED')),
            rejected=Count('id', filter=Q(status='REJECTED')),
            critical=Count('id', filter=Q(severity='CRITICAL')),
            passenger_reported=Count('id', filter=Q(reporter_role='PASSENGER')),
            rider_reported=Count('id', filter=Q(reporter_role='RIDER')),
            average_resolution=Avg(ExpressionWrapper(
                F('resolved_at') - F('created_at'),
                output_field=DurationField(),
            ), filter=Q(resolved_at__isnull=False)),
        )
        average = totals['average_resolution']
        average_minutes = average.total_seconds() / 60 if average is not None else None
        data = {
            'total_incidents': totals['total'],
            'newly_submitted': totals['newly_submitted'],
            'under_review': totals['under_review'],
            'investigating': totals['investigating'],
            'resolved': totals['resolved'],
            'rejected': totals['rejected'],
            'critical': totals['critical'],
            'passenger_reported': totals['passenger_reported'],
            'rider_reported': totals['rider_reported'],
            'average_resolution_minutes': average_minutes,
            'by_type': [
                {'key': row['incident_type'], 'count': row['count']}
                for row in queryset.values('incident_type').annotate(count=Count('id')).order_by('incident_type')
            ],
            'by_severity': [
                {'key': row['severity'], 'count': row['count']}
                for row in queryset.values('severity').annotate(count=Count('id')).order_by('severity')
            ],
            'by_status': [
                {'key': row['status'], 'count': row['count']}
                for row in queryset.values('status').annotate(count=Count('id')).order_by('status')
            ],
            'recent': list(queryset.order_by('-created_at').values(
                'incident_reference', 'incident_type', 'severity', 'status', 'created_at',
            )[:10]),
        }
        return _success('Incident statistics retrieved.', data)


class AdminIncidentAssignView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_assign',
        summary='Assign an incident to an administrator',
        request=AssignIncidentSerializer,
        responses=AdminIncidentResponseSerializer,
    )
    def post(self, request, incident_id):
        incident = get_object_or_404(Incident, pk=incident_id)
        serializer = AssignIncidentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignee = get_object_or_404(User, pk=serializer.validated_data['assigned_admin_id'])
        incident = _service_call(assign_incident, incident, request.user, assignee)
        return _success('Incident assigned.', AdminIncidentSerializer(incident).data)


class AdminIncidentStatusView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_change_status',
        summary='Change an incident status using an allowed transition',
        request=IncidentStatusChangeSerializer,
        responses=AdminIncidentResponseSerializer,
    )
    def post(self, request, incident_id):
        incident = get_object_or_404(Incident, pk=incident_id)
        serializer = IncidentStatusChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        incident = _service_call(
            change_incident_status,
            incident,
            request.user,
            values['status'],
            values['reason'],
            resolution_summary=values['resolution_summary'],
        )
        return _success('Incident status updated.', AdminIncidentSerializer(incident).data)


class AdminIncidentRequestInformationView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_request_information',
        summary='Request additional information from the reporter',
        request=InformationRequestCreateSerializer,
        responses=InformationRequestResponseSerializer,
    )
    def post(self, request, incident_id):
        incident = get_object_or_404(Incident, pk=incident_id)
        serializer = InformationRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = _service_call(
            request_information,
            incident,
            request.user,
            serializer.validated_data['request_text'],
            serializer.validated_data.get('due_at'),
        )
        return _success('Additional information requested.', IncidentInformationRequestSerializer(record).data, status.HTTP_201_CREATED)


class AdminIncidentResolveView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_resolve',
        summary='Resolve an incident and record findings',
        request=IncidentResolutionSerializer,
        responses=AdminIncidentResponseSerializer,
    )
    def post(self, request, incident_id):
        incident = get_object_or_404(Incident, pk=incident_id)
        serializer = IncidentResolutionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        incident = _service_call(
            change_incident_status,
            incident,
            request.user,
            'RESOLVED',
            values['reason'],
            resolution_summary=values['resolution_summary'],
        )
        return _success('Incident resolved.', AdminIncidentSerializer(incident).data)


class AdminIncidentRejectView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_reject',
        summary='Reject an invalid incident report with an explanation',
        request=IncidentRejectionSerializer,
        responses=AdminIncidentResponseSerializer,
    )
    def post(self, request, incident_id):
        incident = get_object_or_404(Incident, pk=incident_id)
        serializer = IncidentRejectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        incident = _service_call(
            change_incident_status,
            incident,
            request.user,
            'REJECTED',
            serializer.validated_data['reason'],
        )
        return _success('Incident rejected.', AdminIncidentSerializer(incident).data)


class AdminIncidentCloseView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_close',
        summary='Close a resolved incident',
        request=None,
        responses=AdminIncidentResponseSerializer,
    )
    def post(self, request, incident_id):
        incident = get_object_or_404(Incident, pk=incident_id)
        incident = _service_call(change_incident_status, incident, request.user, 'CLOSED', 'Incident closed.')
        return _success('Incident closed.', AdminIncidentSerializer(incident).data)


class AdminIncidentEvidenceReviewView(APIView):
    permission_classes = [IsIncidentAdministrator]

    @extend_schema(
        operation_id='incidents_admin_evidence_review',
        summary='Approve or reject submitted evidence',
        request=EvidenceReviewSerializer,
        responses=IncidentEvidenceResponseSerializer,
    )
    def post(self, request, evidence_id):
        evidence = get_object_or_404(IncidentEvidence.objects.select_related('incident'), pk=evidence_id)
        serializer = EvidenceReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        evidence = _service_call(
            review_evidence,
            evidence,
            request.user,
            serializer.validated_data['decision'],
            serializer.validated_data['notes'],
        )
        return _success('Evidence reviewed.', AdminIncidentEvidenceSerializer(evidence).data)
