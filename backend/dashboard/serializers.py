from rest_framework import serializers

from accounts.models import User
from emergency.models import EmergencyAlert
from identification.models import IdentificationProfile, IdentificationLog
from incidents.models import Incident
from notifications.models import Notification
from passengers.models import PassengerProfile
from riders.models import RiderProfile, Motorcycle
from trips.models import Trip

from .models import AdminAuditLog


class DashboardResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = serializers.JSONField()


class DashboardListResponseSerializer(DashboardResponseSerializer):
    pagination = serializers.DictField()


class UserAdminUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone_number', 'is_active')


class AccountActionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class RiderDecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class MotorcycleDecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class PassengerDecisionSerializer(serializers.Serializer):
    comments = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class AdminAssignSerializer(serializers.Serializer):
    assigned_admin_id = serializers.IntegerField(min_value=1)


class EmergencyActionSerializer(serializers.Serializer):
    notes = serializers.CharField(max_length=5000, required=False, allow_blank=True, default='')
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class IncidentStatusSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')
    resolution_summary = serializers.CharField(max_length=5000, required=False, allow_blank=True, default='')


class IncidentAssignSerializer(serializers.Serializer):
    assigned_admin_id = serializers.IntegerField(min_value=1)


class IncidentInformationRequestSerializer(serializers.Serializer):
    request_text = serializers.CharField(max_length=3000)
    due_at = serializers.DateTimeField(required=False, allow_null=True)


class EvidenceReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=('APPROVED', 'REJECTED'))
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class IdentificationRevokeSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='ADMIN_REVOKED')


class AnnouncementSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=180)
    message = serializers.CharField(max_length=2000)
    audience = serializers.ChoiceField(choices=('ALL', 'RIDERS', 'PASSENGERS', 'ADMINS'))
    priority = serializers.ChoiceField(choices=('LOW', 'NORMAL', 'HIGH', 'CRITICAL'), default='NORMAL')


class UserSummarySerializer(serializers.ModelSerializer):
    profile_status = serializers.SerializerMethodField()
    district = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'first_name', 'last_name', 'email',
            'phone_number', 'role', 'is_active', 'is_verified',
            'profile_status', 'district', 'created_at',
        )
        read_only_fields = fields

    def get_profile_status(self, obj):
        if obj.role == 'RIDER':
            profile = getattr(obj, 'rider_profile', None)
            return profile.status if profile else None
        if obj.role == 'PASSENGER':
            profile = getattr(obj, 'passenger_profile', None)
            return profile.account_status if profile else None
        return 'ACTIVE' if obj.is_active else 'SUSPENDED'

    def get_district(self, obj):
        profile = getattr(obj, 'rider_profile', None) or getattr(obj, 'passenger_profile', None)
        return getattr(profile, 'district', None)


class AdminAuditLogSerializer(serializers.ModelSerializer):
    administrator_username = serializers.CharField(source='administrator.username', read_only=True)

    class Meta:
        model = AdminAuditLog
        fields = (
            'id', 'administrator_id', 'administrator_username', 'action',
            'target_model', 'target_object_id', 'description',
            'previous_values', 'new_values', 'ip_address', 'user_agent', 'timestamp',
        )
        read_only_fields = fields
