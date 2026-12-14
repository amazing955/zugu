from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from rest_framework_simplejwt.tokens import RefreshToken

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from .services.phone_verification import (
    normalize_ugandan_phone_number,
    register_with_phone_verification,
)

User = get_user_model()


class UserRegistrationSerializer(serializers.ModelSerializer):

    phone_number = serializers.CharField(required=True, max_length=15)
    verification_code = serializers.RegexField(
        regex=r'^[0-9]{6}$',
        write_only=True,
        required=True,
    )
    password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )

    password2 = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'phone_number',
            'verification_code',
            'password',
            'password2',
            'role',
        ]

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({
                'password': 'Passwords do not match.'
            })

        if attrs['role'] not in ['PASSENGER', 'RIDER']:
            raise serializers.ValidationError({'role': 'Only Passenger and Rider registration is allowed.'})
        if attrs['role'] == 'RIDER' and not self.context.get('allow_rider_application', False):
            raise serializers.ValidationError({'role': 'Rider accounts must use the rider application registration process.'})

        return attrs

    def validate_phone_number(self, value):
        try:
            return normalize_ugandan_phone_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc

    def create(self, validated_data):
        user = register_with_phone_verification(validated_data)
        if user is None:
            raise serializers.ValidationError({
                'verification_code': 'The code is invalid or expired. Request a new code and try again.'
            })
        return user


class PhoneVerificationRequestSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=32)

    def validate_phone_number(self, value):
        try:
            return normalize_ugandan_phone_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc



        


class ZuguTokenSerializer(TokenObtainPairSerializer):

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        token['username'] = user.username
        token['role'] = user.role
        token['email'] = user.email

        return token

    def validate(self, attrs):
        identifier = attrs.get(self.username_field)
        if identifier and not User.objects.filter(username=identifier).exists():
            try:
                normalized_phone = normalize_ugandan_phone_number(identifier)
            except DjangoValidationError:
                normalized_phone = None
            if normalized_phone:
                matched_user = User.objects.filter(phone_number=normalized_phone).first()
                if matched_user:
                    attrs[self.username_field] = matched_user.username

        data = super().validate(attrs)

        data['user'] = {
            'id': self.user.id,
            'username': self.user.username,
            'email': self.user.email,
            'phone_number': self.user.phone_number,
            'role': self.user.role,
            'is_verified': self.user.is_verified,
        }

        return data








User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'phone_number',
            'role',
            'profile_photo',
            'is_verified',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'username',
            'role',
            'is_verified',
            'created_at',
        ]



class UserProfileUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'email',
            'phone_number',
            'profile_photo',
        ]

    def validate_phone_number(self, value):
        if value:
            queryset = User.objects.filter(phone_number=value)

            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)

            if queryset.exists():
                raise serializers.ValidationError(
                    "This phone number is already registered."
                )

        return value

    def update(self, instance, validated_data):
        if (
            'phone_number' in validated_data
            and validated_data['phone_number'] != instance.phone_number
        ):
            validated_data['phone_number_verified_at'] = None
        return super().update(instance, validated_data)




class ChangePasswordSerializer(serializers.Serializer):

    current_password = serializers.CharField(
        write_only=True,
        required=True
    )

    new_password = serializers.CharField(
        write_only=True,
        required=True
    )

    confirm_password = serializers.CharField(
        write_only=True,
        required=True
    )

    def validate(self, attrs):

        user = self.context['request'].user

        # Check current password
        if not user.check_password(attrs['current_password']):
            raise serializers.ValidationError({
                'current_password': 'Your current password is incorrect.'
            })

        # Confirm new passwords match
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({
                'confirm_password': 'New passwords do not match.'
            })

        # Prevent reusing the current password
        if user.check_password(attrs['new_password']):
            raise serializers.ValidationError({
                'new_password': 'New password must be different from your current password.'
            })

        # Apply Django password validation
        try:
            validate_password(attrs['new_password'], user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                'new_password': list(error.messages)
            })

        return attrs



class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate_refresh(self, value):
        try:
            RefreshToken(value)
        except Exception:
            raise serializers.ValidationError("Invalid or expired refresh token.")
        return value