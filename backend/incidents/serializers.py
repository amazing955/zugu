from rest_framework import serializers

from .models import (
    Incident,
    IncidentActivity,
    IncidentEvidence,
    IncidentInformationRequest,
    IncidentStatusHistory,
)
from .validators import validate_evidence_file


class IncidentCreateSerializer(serializers.Serializer):
    reported_rider_id = serializers.IntegerField(min_value=1, required=False)
    reported_passenger_id = serializers.IntegerField(min_value=1, required=False)
    trip_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    incident_type = serializers.ChoiceField(choices=Incident.TYPE_CHOICES)
    category = serializers.ChoiceField(choices=Incident.CATEGORY_CHOICES, default='OTHER')
    severity = serializers.ChoiceField(choices=Incident.SEVERITY_CHOICES, default='MEDIUM')
    description = serializers.CharField(max_length=5000)
    incident_at = serializers.DateTimeField()
    location_description = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-90, max_value=90, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-180, max_value=180, required=False, allow_null=True)

    def validate(self, attrs):
        if (attrs.get('latitude') is None) != (attrs.get('longitude') is None):
            raise serializers.ValidationError('Latitude and longitude must be provided together.')
        role = getattr(self.context['request'].user, 'role', None)
        if role == 'PASSENGER':
            if not attrs.get('reported_rider_id') or attrs.get('reported_passenger_id') is not None:
                raise serializers.ValidationError({'reported_rider_id': 'A passenger must report a rider.'})
        elif role == 'RIDER':
            if not attrs.get('reported_passenger_id') or attrs.get('reported_rider_id') is not None:
                raise serializers.ValidationError({'reported_passenger_id': 'A rider must report a passenger.'})
        else:
            raise serializers.ValidationError('Only riders and passengers can report incidents.')
        return attrs


class IncidentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Incident
        fields = (
            'incident_type', 'category', 'severity', 'description',
            'incident_at', 'location_description', 'latitude', 'longitude',
        )

    def validate(self, attrs):
        latitude = attrs.get('latitude', self.instance.latitude)
        longitude = attrs.get('longitude', self.instance.longitude)
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError('Latitude and longitude must be provided together.')
        return attrs


class IncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Incident
        fields = (
            'id', 'incident_reference', 'reporter_role', 'incident_type', 'category',
            'severity', 'description', 'incident_at', 'location_description',
            'latitude', 'longitude', 'trip_id', 'status', 'created_at', 'updated_at',
            'resolved_at', 'closed_at', 'resolution_summary', 'reporter_status_message',
        )
        read_only_fields = fields


class AdminIncidentSerializer(serializers.ModelSerializer):
    reported_by_id = serializers.IntegerField(read_only=True)
    reported_by_username = serializers.CharField(source='reported_by.username', read_only=True)
    reported_rider_id = serializers.IntegerField(read_only=True, allow_null=True)
    reported_passenger_id = serializers.IntegerField(read_only=True, allow_null=True)
    assigned_admin_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Incident
        fields = (
            'id', 'incident_reference', 'reported_by_id', 'reported_by_username',
            'reporter_role', 'reported_rider_id', 'reported_passenger_id', 'trip_id',
            'incident_type', 'category', 'severity', 'description', 'incident_at',
            'location_description', 'latitude', 'longitude', 'status', 'assigned_admin_id',
            'resolution_summary', 'reporter_status_message', 'created_at',
            'updated_at', 'resolved_at', 'closed_at',
        )
        read_only_fields = fields


class IncidentEvidenceUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    description = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    information_request_id = serializers.IntegerField(min_value=1, required=False)

    def validate_file(self, value):
        evidence_type, content_type, extension = validate_evidence_file(value)
        self._validated_file_metadata = (evidence_type, content_type, extension)
        return value

    def validated_file_metadata(self):
        return self._validated_file_metadata


class IncidentEvidenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentEvidence
        fields = (
            'id', 'evidence_type', 'file_size', 'description', 'uploaded_at',
            'verification_status', 'reviewed_at',
        )
        read_only_fields = fields


class AdminIncidentEvidenceSerializer(IncidentEvidenceSerializer):
    reviewed_by_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta(IncidentEvidenceSerializer.Meta):
        fields = IncidentEvidenceSerializer.Meta.fields + ('reviewed_by_id', 'review_notes')


class EvidenceReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=('APPROVED', 'REJECTED'))
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class IncidentStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentStatusHistory
        fields = ('previous_status', 'new_status', 'timestamp')
        read_only_fields = fields


class AdminIncidentStatusHistorySerializer(IncidentStatusHistorySerializer):
    changed_by_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta(IncidentStatusHistorySerializer.Meta):
        fields = IncidentStatusHistorySerializer.Meta.fields + ('reason', 'changed_by_id')


class IncidentActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentActivity
        fields = ('activity_type', 'summary', 'created_at')
        read_only_fields = fields


class IncidentInformationRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentInformationRequest
        fields = (
            'id', 'request_text', 'requested_at', 'due_at',
            'response_text', 'responded_at',
        )
        read_only_fields = fields


class InformationRequestCreateSerializer(serializers.Serializer):
    request_text = serializers.CharField(max_length=3000)
    due_at = serializers.DateTimeField(required=False, allow_null=True)


class InformationResponseSerializer(serializers.Serializer):
    response_text = serializers.CharField(max_length=5000)


class AssignIncidentSerializer(serializers.Serializer):
    assigned_admin_id = serializers.IntegerField(min_value=1)


class IncidentStatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Incident.STATUS_CHOICES)
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')
    resolution_summary = serializers.CharField(max_length=5000, required=False, allow_blank=True, default='')


class IncidentResolutionSerializer(serializers.Serializer):
    resolution_summary = serializers.CharField(max_length=5000)
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class IncidentRejectionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000)


class IncidentResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentSerializer()


class IncidentPaginationSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    page = serializers.IntegerField()
    pages = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)


class AdminIncidentResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = AdminIncidentSerializer()


class IncidentListResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentSerializer(many=True)
    pagination = IncidentPaginationSerializer()


class AdminIncidentListResponseSerializer(IncidentListResponseSerializer):
    data = AdminIncidentSerializer(many=True)


class IncidentEvidenceResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentEvidenceSerializer()


class IncidentEvidenceListResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentEvidenceSerializer(many=True)


class InformationRequestResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentInformationRequestSerializer()


class InformationRequestsResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentInformationRequestSerializer(many=True)


class IncidentHistoryResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentStatusHistorySerializer(many=True)


class IncidentActivitiesResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentActivitySerializer(many=True)


class IncidentStatisticsGroupSerializer(serializers.Serializer):
    key = serializers.CharField()
    count = serializers.IntegerField()


class RecentIncidentStatisticsSerializer(serializers.Serializer):
    incident_reference = serializers.CharField()
    incident_type = serializers.CharField()
    severity = serializers.CharField()
    status = serializers.CharField()
    created_at = serializers.DateTimeField()


class IncidentStatisticsDataSerializer(serializers.Serializer):
    total_incidents = serializers.IntegerField()
    newly_submitted = serializers.IntegerField()
    under_review = serializers.IntegerField()
    investigating = serializers.IntegerField()
    resolved = serializers.IntegerField()
    rejected = serializers.IntegerField()
    critical = serializers.IntegerField()
    passenger_reported = serializers.IntegerField()
    rider_reported = serializers.IntegerField()
    average_resolution_minutes = serializers.FloatField(allow_null=True)
    by_type = IncidentStatisticsGroupSerializer(many=True)
    by_severity = IncidentStatisticsGroupSerializer(many=True)
    by_status = IncidentStatisticsGroupSerializer(many=True)
    recent = RecentIncidentStatisticsSerializer(many=True)


class IncidentStatisticsResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IncidentStatisticsDataSerializer()
