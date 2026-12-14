from django.urls import reverse

from rest_framework import serializers

from .models import IdentificationLog, IdentificationProfile, QRReference, TripIdentityVerification


class IdentificationSerializer(serializers.ModelSerializer):
    qr_active = serializers.SerializerMethodField()
    qr_url = serializers.SerializerMethodField()
    qr_image_url = serializers.SerializerMethodField()

    class Meta:
        model = IdentificationProfile
        fields = (
            'identification_number', 'identification_type', 'is_active',
            'qr_active', 'qr_url', 'qr_image_url', 'created_at', 'updated_at',
        )
        read_only_fields = fields

    def get_qr_active(self, obj) -> bool:
        if hasattr(obj, 'active_reference_count'):
            return obj.active_reference_count > 0
        return QRReference.objects.filter(identification=obj, is_active=True).exists()

    def get_qr_url(self, obj) -> str | None:
        reference = QRReference.objects.filter(identification=obj, is_active=True).first()
        if reference is None:
            return None
        from .qr_service import verification_url

        return verification_url(reference.reference)

    def get_qr_image_url(self, obj) -> str:
        return reverse('identification-my-qr')


class QRVerificationRequestSerializer(serializers.Serializer):
    secure_reference = serializers.CharField(max_length=2048, trim_whitespace=True)


class QRIdentitySerializer(serializers.Serializer):
    identification_number = serializers.CharField()
    identification_type = serializers.ChoiceField(choices=('RIDER', 'PASSENGER'))
    display_name = serializers.CharField()
    profile_photo_url = serializers.URLField(allow_null=True)
    verification_status = serializers.CharField()
    account_status = serializers.CharField()
    is_eligible = serializers.BooleanField()
    identity_match = serializers.BooleanField()
    last_verification_at = serializers.DateTimeField(allow_null=True)
    motorcycle_verification_status = serializers.CharField()
    motorcycle = serializers.DictField(allow_null=True)


class QRVerificationResponseSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=(
        'VALID_AND_VERIFIED', 'VALID_BUT_PENDING', 'VALID_BUT_UNVERIFIED',
        'SUSPENDED', 'INACTIVE', 'REVOKED_QR', 'INVALID_QR', 'NOT_FOUND',
    ))
    identity = QRIdentitySerializer(allow_null=True)


class IdentificationResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IdentificationSerializer()


class QRStatusResponseSerializer(serializers.Serializer):
    identification_number = serializers.CharField()
    qr_active = serializers.BooleanField()
    verification_url = serializers.URLField(allow_null=True)
    qr_image_url = serializers.URLField()


class QRVerificationEnvelopeSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = QRVerificationResponseSerializer()


class TripIdentityVerificationSerializer(serializers.ModelSerializer):
    expected_participant_role = serializers.SerializerMethodField()

    class Meta:
        model = TripIdentityVerification
        fields = (
            'verification_result', 'identity_matches',
            'expected_participant_role', 'timestamp',
        )
        read_only_fields = fields

    def get_expected_participant_role(self, obj) -> str:
        return obj.expected_participant.role


class TripIdentityVerificationResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = TripIdentityVerificationSerializer()


class TripIdentityStatusSerializer(serializers.Serializer):
    confirmed = serializers.BooleanField()
    result = serializers.CharField()
    verified_at = serializers.DateTimeField(allow_null=True)


class TripVerificationStatusDataSerializer(serializers.Serializer):
    trip_id = serializers.CharField()
    trip_status = serializers.CharField()
    trip_pin_verified = serializers.BooleanField()
    passenger_confirmation = TripIdentityStatusSerializer()
    rider_confirmation = TripIdentityStatusSerializer()
    trip_started = serializers.BooleanField()


class TripVerificationStatusResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = TripVerificationStatusDataSerializer()


class IdentificationLogSerializer(serializers.ModelSerializer):
    associated_trip_id = serializers.CharField(source='associated_trip.trip_id', read_only=True, allow_null=True)

    class Meta:
        model = IdentificationLog
        fields = (
            'identification_type', 'outcome', 'verification_method',
            'associated_trip_id', 'timestamp',
        )
        read_only_fields = fields


class IdentificationLogResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IdentificationLogSerializer(many=True)


class TripIdentityHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TripIdentityVerification
        fields = (
            'verification_result', 'identity_matches',
            'verification_method', 'timestamp',
        )
        read_only_fields = fields


class TripIdentityHistoryResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = TripIdentityHistorySerializer(many=True)


class AdminIdentificationSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)
    qr_active = serializers.SerializerMethodField()
    active_reference_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = IdentificationProfile
        fields = (
            'id', 'user_id', 'username', 'identification_number',
            'identification_type', 'is_active', 'qr_active',
            'active_reference_count', 'created_at', 'updated_at',
        )
        read_only_fields = fields

    def get_qr_active(self, obj) -> bool:
        return QRReference.objects.filter(identification=obj, is_active=True).exists()


class AdminIdentificationResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = AdminIdentificationSerializer()


class AdminIdentificationLogSerializer(serializers.ModelSerializer):
    initiated_by_id = serializers.IntegerField(read_only=True, allow_null=True)
    associated_trip_id = serializers.CharField(source='associated_trip.trip_id', read_only=True, allow_null=True)
    scanned_identification_number = serializers.CharField(
        source='scanned_identification.identification_number',
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = IdentificationLog
        fields = (
            'initiated_by_id', 'scanned_identification_number',
            'identification_type', 'outcome', 'verification_method',
            'associated_trip_id', 'metadata', 'timestamp',
        )
        read_only_fields = fields


class AdminTripIdentityVerificationSerializer(serializers.ModelSerializer):
    trip_id = serializers.CharField(source='trip.trip_id', read_only=True)
    verified_user_id = serializers.IntegerField(read_only=True)
    expected_participant_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = TripIdentityVerification
        fields = (
            'trip_id', 'verified_user_id', 'expected_participant_id',
            'verification_result', 'identity_matches',
            'verification_method', 'metadata', 'timestamp',
        )
        read_only_fields = fields


class IdentificationAdminListResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = AdminIdentificationSerializer(many=True)


class AdminIdentificationLogsDataSerializer(serializers.Serializer):
    logs = AdminIdentificationLogSerializer(many=True)
    trip_verifications = AdminTripIdentityVerificationSerializer(many=True)


class AdminIdentificationLogsResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = AdminIdentificationLogsDataSerializer()


class IdentificationStatisticsDataSerializer(serializers.Serializer):
    total_identifications = serializers.IntegerField()
    active_identifications = serializers.IntegerField()
    active_rider_identifications = serializers.IntegerField()
    active_passenger_identifications = serializers.IntegerField()
    total_scans = serializers.IntegerField()
    successful_scans = serializers.IntegerField()
    mismatches = serializers.IntegerField()
    revoked_scans = serializers.IntegerField()
    trip_identity_checks = serializers.IntegerField()


class IdentificationStatisticsResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()
    message = serializers.CharField()
    data = IdentificationStatisticsDataSerializer()


class AdminIdentificationActionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
