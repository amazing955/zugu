from rest_framework import serializers
from django.core.validators import FileExtensionValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
import os
from accounts.models import User
from .models import (
    RiderProfile, Motorcycle, RiderDocument, Verification,
    EmergencyContact, RiderAccountAction
)


class MotorcycleSerializer(serializers.ModelSerializer):

    class Meta:
        model = Motorcycle
        fields = [
            'id',
            'registration_number',
            'make',
            'model',
            'color',
            'year',
            'ownership_type',
            'is_primary',
            'is_verified',
        ]
        read_only_fields = ['id', 'is_verified']


class RiderRegistrationSerializer(serializers.ModelSerializer):

    motorcycle = MotorcycleSerializer()

    class Meta:
        model = RiderProfile
        fields = [
            'national_id',
            'date_of_birth',
            'address',
            'district',
            'emergency_contact_name',
            'emergency_contact_phone',
            'motorcycle',
        ]

    def validate(self, attrs):
        user = self.context['request'].user

        if user.role != 'RIDER':
            raise serializers.ValidationError(
                "Only registered riders can create rider profiles."
            )

        if RiderProfile.objects.filter(user=user).exists():
            raise serializers.ValidationError(
                "You already have a rider profile."
            )

        return attrs

    def create(self, validated_data):
        motorcycle_data = validated_data.pop('motorcycle')

        rider_profile = RiderProfile.objects.create(
            user=self.context['request'].user,
            **validated_data
        )

        Motorcycle.objects.create(
            rider=rider_profile,
            **motorcycle_data
        )

        return rider_profile


class RiderProfileSerializer(serializers.ModelSerializer):
    motorcycle = MotorcycleSerializer(
        source='motorcycles',
        many=True,
        read_only=True
    )

    username = serializers.CharField(
        source='user.username',
        read_only=True
    )

    phone_number = serializers.CharField(
        source='user.phone_number',
        read_only=True
    )
    documents = serializers.SerializerMethodField()
    account_status = serializers.CharField(read_only=True)
    zugu_id = serializers.CharField(read_only=True)

    class Meta:
        model = RiderProfile
        fields = [
            'id',
            'username',
            'phone_number',
            'national_id',
            'date_of_birth',
            'address',
            'district',
            'emergency_contact_name',
            'emergency_contact_phone',
            'status',
            'account_status',
            'is_online',
            'zugu_id',
            'registration_date',
            'motorcycle',
            'documents',
        ]
        read_only_fields = ['id', 'status', 'account_status', 'is_online', 'zugu_id', 'registration_date']

    def get_documents(self, obj):
        return RiderDocumentSerializer(obj.documents.all(), many=True).data


class RiderProfileUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = RiderProfile
        fields = [
            'date_of_birth',
            'address',
            'district',
            'emergency_contact_name',
            'emergency_contact_phone',
        ]

class MotorcycleCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Motorcycle
        fields = [
            'registration_number',
            'make',
            'model',
            'color',
            'year',
            'ownership_type',
            'is_primary',
        ]


class MotorcycleUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Motorcycle
        fields = [
            'registration_number',
            'make',
            'model',
            'color',
            'year',
            'ownership_type',
            'is_primary',
        ]

    def validate_registration_number(self, value):
        value = value.strip().upper()
        qs = Motorcycle.objects.filter(registration_number=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This motorcycle registration number is already registered.")
        return value


class MotorcycleDetailSerializer(MotorcycleSerializer):
    class Meta(MotorcycleSerializer.Meta):
        fields = MotorcycleSerializer.Meta.fields + ['photo', 'created_at']
        read_only_fields = ['id', 'is_verified', 'created_at']


class MotorcycleCreateSerializer(MotorcycleDetailSerializer):
    class Meta(MotorcycleDetailSerializer.Meta):
        fields = [
            'registration_number', 'make', 'model', 'color', 'year',
            'ownership_type', 'photo', 'is_primary'
        ]

    def validate_registration_number(self, value):
        value = value.strip().upper()
        if Motorcycle.objects.filter(registration_number=value).exists():
            raise serializers.ValidationError("This motorcycle registration number is already registered.")
        return value

    def validate_year(self, value):
        if value is not None:
            from django.utils import timezone
            current_year = timezone.now().year
            if value < 1900 or value > current_year + 1:
                raise serializers.ValidationError("Enter a valid manufacturing year.")
        return value


class RiderDocumentSerializer(serializers.ModelSerializer):
    document_file = serializers.FileField(write_only=False)

    class Meta:
        model = RiderDocument
        fields = [
            'id', 'document_type', 'document_number', 'document_file',
            'status', 'rejection_reason', 'uploaded_at', 'reviewed_at'
        ]
        read_only_fields = ['id', 'status', 'rejection_reason', 'uploaded_at', 'reviewed_at']

    def validate_document_file(self, file):
        allowed_extensions = {'.pdf', '.jpg', '.jpeg', '.png'}
        max_size = 5 * 1024 * 1024
        ext = os.path.splitext(file.name)[1].lower()
        if ext not in allowed_extensions:
            raise serializers.ValidationError("Only PDF, JPG, JPEG and PNG files are allowed.")
        if file.size > max_size:
            raise serializers.ValidationError("Document file size cannot exceed 5 MB.")
        return file

    def validate(self, attrs):
        if self.instance and self.instance.status == 'APPROVED':
            raise serializers.ValidationError("Approved documents cannot be replaced or edited.")
        return attrs

    def update(self, instance, validated_data):
        if instance.status == 'APPROVED':
            raise serializers.ValidationError("Approved documents cannot be replaced or edited.")
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if instance.status == 'REJECTED':
            instance.status = 'PENDING'
            instance.rejection_reason = ''
        instance.save()
        return instance


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = ['id', 'name', 'relationship', 'phone_number', 'is_primary', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_phone_number(self, value):
        digits = ''.join(character for character in value if character.isdigit())
        if len(digits) < 9:
            raise serializers.ValidationError("Enter a valid phone number.")
        return value
