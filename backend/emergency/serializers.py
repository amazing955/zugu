from rest_framework import serializers
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import EmergencyActivity, EmergencyAlert, EmergencyLocationUpdate


class TimezoneAwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        parsed = parse_datetime(value) if isinstance(value, str) else None
        if parsed is not None and not timezone.is_aware(parsed):
            raise serializers.ValidationError('Timestamp must include a timezone.')
        return super().to_internal_value(value)


class EmergencyTriggerSerializer(serializers.Serializer):
    trip_id = serializers.CharField(max_length=30, required=False, allow_blank=False)
    category = serializers.ChoiceField(choices=EmergencyAlert.CATEGORY_CHOICES, default='OTHER')
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')
    cannot_safely_provide_details = serializers.BooleanField(default=False)
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, min_value=-90, max_value=90, required=False,
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, min_value=-180, max_value=180, required=False,
    )
    location_accuracy = serializers.DecimalField(
        max_digits=9, decimal_places=2, min_value=0, max_value=100000,
        required=False, allow_null=True,
    )
    recorded_at = TimezoneAwareDateTimeField(required=False)

    def validate(self, attrs):
        has_latitude = 'latitude' in attrs
        has_longitude = 'longitude' in attrs
        if has_latitude != has_longitude:
            raise serializers.ValidationError('Latitude and longitude must be provided together.')
        if 'location_accuracy' in attrs and not has_latitude:
            raise serializers.ValidationError({'location_accuracy': 'Accuracy requires coordinates.'})
        if 'recorded_at' in attrs and not has_latitude:
            raise serializers.ValidationError({'recorded_at': 'A timestamp requires coordinates.'})
        if attrs.get('cannot_safely_provide_details'):
            if attrs.get('description'):
                raise serializers.ValidationError(
                    {'description': 'Do not provide details when it is unsafe to do so.'}
                )
            attrs['category'] = 'OTHER'
        return attrs


class EmergencyLocationCreateSerializer(serializers.Serializer):
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-90, max_value=90)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-180, max_value=180)
    accuracy = serializers.DecimalField(
        max_digits=9, decimal_places=2, min_value=0, max_value=100000,
        required=False, allow_null=True,
    )
    recorded_at = TimezoneAwareDateTimeField(required=False)


class EmergencyAlertSerializer(serializers.ModelSerializer):
    trip_id = serializers.CharField(source='trip.trip_id', read_only=True, allow_null=True)

    class Meta:
        model = EmergencyAlert
        fields = (
            'id', 'emergency_reference', 'trip_id', 'category', 'description',
            'cannot_safely_provide_details', 'latitude', 'longitude',
            'location_accuracy', 'last_known_location_at', 'status', 'priority',
            'triggered_at', 'acknowledged_at', 'resolved_at', 'created_at', 'updated_at',
        )
        read_only_fields = fields


class EmergencyParticipantAlertSerializer(serializers.ModelSerializer):
    trip_id = serializers.CharField(source='trip.trip_id', read_only=True, allow_null=True)

    class Meta:
        model = EmergencyAlert
        fields = (
            'id', 'emergency_reference', 'trip_id', 'category',
            'cannot_safely_provide_details', 'latitude', 'longitude',
            'location_accuracy', 'last_known_location_at', 'status', 'priority',
            'triggered_at', 'acknowledged_at', 'resolved_at',
        )
        read_only_fields = fields


class AdminEmergencyAlertSerializer(EmergencyAlertSerializer):
    reporter_id = serializers.IntegerField(read_only=True)
    reporter_role = serializers.CharField(source='reporter.role', read_only=True)
    assigned_admin_id = serializers.IntegerField(read_only=True, allow_null=True)
    resolution_notes = serializers.CharField(read_only=True)
    false_alarm_reason = serializers.CharField(read_only=True)

    class Meta(EmergencyAlertSerializer.Meta):
        fields = EmergencyAlertSerializer.Meta.fields + (
            'reporter_id', 'reporter_role', 'assigned_admin_id',
            'resolution_notes', 'false_alarm_reason',
        )


class EmergencyLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyLocationUpdate
        fields = ('latitude', 'longitude', 'accuracy', 'recorded_at', 'source')
        read_only_fields = fields


class EmergencyActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyActivity
        fields = ('action', 'previous_status', 'new_status', 'timestamp')
        read_only_fields = fields


class AdminEmergencyActivitySerializer(EmergencyActivitySerializer):
    description = serializers.CharField(read_only=True)
    actor_id = serializers.IntegerField(read_only=True, allow_null=True)
    metadata = serializers.JSONField(read_only=True)

    class Meta(EmergencyActivitySerializer.Meta):
        fields = EmergencyActivitySerializer.Meta.fields + ('description', 'actor_id', 'metadata')


class EmergencyStatusActionSerializer(serializers.Serializer):
    notes = serializers.CharField(max_length=5000, required=False, allow_blank=True, default='')


class EmergencyFalseAlarmSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000)


class EmergencyAssignSerializer(serializers.Serializer):
    assigned_admin_id = serializers.IntegerField(min_value=1)


class EmergencyEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = EmergencyAlertSerializer()


class AdminEmergencyEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = AdminEmergencyAlertSerializer()


class EmergencyListEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = EmergencyAlertSerializer(many=True)
    pagination = serializers.DictField()


class AdminEmergencyListEnvelopeSerializer(EmergencyListEnvelopeSerializer):
    data = AdminEmergencyAlertSerializer(many=True)


class EmergencyLocationListEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = EmergencyLocationSerializer(many=True)
    pagination = serializers.DictField()


class EmergencyLocationEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = EmergencyLocationSerializer()


class EmergencyActivityListEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = EmergencyActivitySerializer(many=True)
    pagination = serializers.DictField()


class AdminEmergencyActivityListEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = AdminEmergencyActivitySerializer(many=True)
    pagination = serializers.DictField()


class EmergencyStatisticsSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    active = serializers.IntegerField()
    acknowledged = serializers.IntegerField()
    responding = serializers.IntegerField()
    resolved = serializers.IntegerField()
    false_alarm = serializers.IntegerField()
    cancelled = serializers.IntegerField()


class EmergencyStatisticsEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = EmergencyStatisticsSerializer()
