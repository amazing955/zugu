from rest_framework import serializers

from .models import DeviceToken, Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    related_trip_id = serializers.CharField(source='related_trip.trip_id', read_only=True, allow_null=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'title', 'message', 'notification_type', 'priority',
            'related_trip_id', 'data', 'is_read', 'read_at',
            'is_archived', 'created_at',
        ]
        read_only_fields = fields


class NotificationResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = NotificationSerializer()


class ReadAllResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = serializers.DictField()


class UnreadCountResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = serializers.DictField(child=serializers.IntegerField())


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = [
            'in_app_enabled', 'push_enabled', 'trip_updates_enabled',
            'safety_alerts_enabled', 'verification_updates_enabled',
            'marketing_enabled', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class DeviceTokenInputSerializer(serializers.ModelSerializer):
    device_token = serializers.CharField(validators=[])

    class Meta:
        model = DeviceToken
        fields = ['device_token', 'platform', 'device_name']

    def validate_device_token(self, value):
        value = value.strip()
        if not value or len(value) > 4096:
            raise serializers.ValidationError("Provide a valid device token.")
        return value


class DeviceTokenSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceToken
        fields = ['id', 'platform', 'device_name', 'is_active', 'last_used_at', 'created_at']
        read_only_fields = fields


class DeviceTokenResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = DeviceTokenSerializer()


class AnnouncementSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=180)
    message = serializers.CharField(max_length=2000)
    notification_type = serializers.ChoiceField(
        choices=['SYSTEM_ANNOUNCEMENT', 'SAFETY_ALERT', 'GENERAL'],
        default='SYSTEM_ANNOUNCEMENT',
    )
    priority = serializers.ChoiceField(
        choices=['LOW', 'NORMAL', 'HIGH', 'CRITICAL'],
        default='NORMAL',
    )
    recipient_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        allow_empty=False,
    )
    audience = serializers.ChoiceField(
        choices=['PASSENGERS', 'RIDERS', 'ALL'],
        required=False,
    )
    data = serializers.JSONField(required=False, default=dict)

    def validate(self, attrs):
        if not attrs.get('recipient_ids') and not attrs.get('audience'):
            raise serializers.ValidationError("Specify recipient_ids or an audience.")
        if attrs.get('recipient_ids') and attrs.get('audience'):
            raise serializers.ValidationError("Choose recipient_ids or audience, not both.")
        return attrs


class NotificationStatisticsDeliverySerializer(serializers.Serializer):
    channel = serializers.CharField()
    status = serializers.CharField()
    count = serializers.IntegerField()


class NotificationStatisticsCategorySerializer(serializers.Serializer):
    notification_type = serializers.CharField()
    count = serializers.IntegerField()


class RecentNotificationStatisticsSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    recipient_id = serializers.IntegerField()
    title = serializers.CharField()
    notification_type = serializers.CharField()
    priority = serializers.CharField()
    created_at = serializers.DateTimeField()


class NotificationStatisticsDataSerializer(serializers.Serializer):
    total_notifications = serializers.IntegerField()
    deliveries = NotificationStatisticsDeliverySerializer(many=True)
    categories = NotificationStatisticsCategorySerializer(many=True)
    recent = RecentNotificationStatisticsSerializer(many=True)


class NotificationStatisticsResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = NotificationStatisticsDataSerializer()
