import os
from rest_framework import serializers

from .models import (
    PassengerProfile,
    PassengerEmergencyContact,
    PassengerVerification,
    PassengerDocument,
)


def validate_phone(value):
    digits = ''.join(character for character in value if character.isdigit())
    if len(digits) < 9 or len(digits) > 15:
        raise serializers.ValidationError("Enter a valid international or Ugandan phone number.")
    return value


class PassengerProfileSerializer(serializers.ModelSerializer):
    passenger_id = serializers.CharField(read_only=True)
    profile_photo = serializers.ImageField(source='user.profile_photo', read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = PassengerProfile
        fields = [
            'id', 'passenger_id', 'full_name', 'profile_photo',
            'date_of_birth', 'gender', 'address', 'district',
            'sub_county', 'bio', 'profile_completed', 'account_status',
            'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'passenger_id', 'profile_completed', 'account_status',
            'created_at', 'updated_at',
        ]

    def get_full_name(self, obj):
        return obj.user.get_full_name() or obj.user.username


class PassengerProfileCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PassengerProfile
        fields = ['date_of_birth', 'gender', 'address', 'district', 'sub_county', 'bio']

    def validate_district(self, value):
        if not value.strip():
            raise serializers.ValidationError("District is required.")
        return value.strip()


class PassengerProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PassengerProfile
        fields = ['date_of_birth', 'gender', 'address', 'district', 'sub_county', 'bio']


class PassengerEmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = PassengerEmergencyContact
        fields = [
            'id', 'full_name', 'relationship', 'phone_number',
            'email', 'is_primary', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_phone_number(self, value):
        return validate_phone(value)


class PassengerDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PassengerDocument
        fields = [
            'id', 'document_type', 'document_file', 'document_number',
            'status', 'rejection_reason', 'uploaded_at', 'reviewed_at'
        ]
        read_only_fields = ['id', 'status', 'rejection_reason', 'uploaded_at', 'reviewed_at']

    def validate_document_file(self, file):
        extension = os.path.splitext(file.name)[1].lower()
        if extension not in {'.pdf', '.jpg', '.jpeg', '.png'}:
            raise serializers.ValidationError("Only PDF, JPG, JPEG and PNG files are allowed.")
        if file.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Document file cannot exceed 5 MB.")
        return file
