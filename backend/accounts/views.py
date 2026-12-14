from django.shortcuts import render
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.permissions import AllowAny
from .serializers import ZuguTokenSerializer
from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.exceptions import APIException, Throttled, ValidationError
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .serializers import UserProfileUpdateSerializer
from .serializers import ChangePasswordSerializer
from rest_framework_simplejwt.views import TokenRefreshView
from .serializers import UserProfileSerializer
from .serializers import LogoutSerializer
# Create your views here.
from rest_framework import generics, permissions
from .models import User
from .serializers import UserRegistrationSerializer
from .serializers import PhoneVerificationRequestSerializer
from .services.phone_verification import (
    PhoneVerificationRateLimited,
    request_phone_verification,
)
from .services.sms import SMSProviderUnavailable
from django.core.exceptions import ValidationError as DjangoValidationError, ImproperlyConfigured
from rest_framework_simplejwt.tokens import RefreshToken
from django.conf import settings
from django.db import IntegrityError
from .services.google_auth import (
    GoogleAuthenticationError,
    GoogleConfigurationError,
    authenticate_google_token,
    create_google_passenger,
)
from rest_framework_simplejwt.exceptions import TokenError


class SMSServiceUnavailable(APIException):
    status_code = 503
    default_detail = 'Phone verification SMS is currently unavailable. Please try again later.'
    default_code = 'sms_unavailable'


class UserRegistrationView(generics.CreateAPIView):

    queryset = User.objects.all()

    serializer_class = UserRegistrationSerializer

    permission_classes = [permissions.AllowAny]


class PhoneVerificationRequestView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'phone_verification'

    def post(self, request):
        serializer = PhoneVerificationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            request_phone_verification(serializer.validated_data['phone_number'])
        except PhoneVerificationRateLimited as exc:
            raise Throttled(detail='Please wait before requesting another verification code.') from exc
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages) from exc
        except (SMSProviderUnavailable, ImproperlyConfigured) as exc:
            raise SMSServiceUnavailable() from exc

        return Response({
            'success': True,
            'message': 'A verification code has been sent to your phone.',
        })


class ZuguLoginView(TokenObtainPairView):

    serializer_class = ZuguTokenSerializer

    permission_classes = [AllowAny]



class CurrentUserView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        serializer = UserProfileSerializer(request.user)

        return Response({
            'success': True,
            'message': 'User profile retrieved successfully.',
            'user': serializer.data
        })



class UpdateProfileView(APIView):

    permission_classes = [IsAuthenticated]

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser
    ]

    def put(self, request):

        serializer = UserProfileUpdateSerializer(
            request.user,
            data=request.data
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({
            'success': True,
            'message': 'Profile updated successfully.',
            'user': UserProfileSerializer(request.user).data
        })

    def patch(self, request):

        serializer = UserProfileUpdateSerializer(
            request.user,
            data=request.data,
            partial=True
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({
            'success': True,
            'message': 'Profile updated successfully.',
            'user': UserProfileSerializer(request.user).data
        })



class ChangePasswordView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)

        user = request.user

        user.set_password(
            serializer.validated_data['new_password']
        )

        user.save()

        return Response({
            'success': True,
            'message': 'Password changed successfully. Please log in again.'
        })


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            token = RefreshToken(serializer.validated_data['refresh'])
            token.blacklist()

            return Response({
                'success': True,
                'message': 'Logged out successfully.'
            }, status=200)

        except TokenError:
            return Response({
                'success': False,
                'message': 'Invalid or expired refresh token.'
            }, status=400)

class GoogleAuthView(APIView):
    """
    Google sign-in for existing linked passengers and Google registration for
    new passengers. New accounts must still complete ZUGU phone OTP verification.
    Authenticated passengers can link Google to their existing account.
    """
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'google_auth'

    def post(self, request):
        id_token = request.data.get('id_token')
        if not isinstance(id_token, str) or not id_token.strip():
            raise ValidationError({'id_token': 'A Google ID token is required.'})

        try:
            identity = authenticate_google_token(id_token.strip())
        except GoogleConfigurationError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except GoogleAuthenticationError as exc:
            raise ValidationError({'id_token': 'Google authentication failed. Please try again.'}) from exc

        google_id = identity['sub']
        email = identity['email'].strip().lower()

        # Existing Google-linked account: sign in.
        user = User.objects.filter(google_id=google_id).first()
        if user is not None:
            if user.role != 'PASSENGER' or not user.phone_number_verified_at:
                raise ValidationError({'detail': 'This Google account is not eligible for passenger sign-in.'})
            return self._token_response(user, status_code=200)

        # Linking is only allowed from an already authenticated passenger account.
        if request.user and request.user.is_authenticated:
            user = request.user
            if user.role != 'PASSENGER':
                raise ValidationError({'detail': 'Google sign-in can only be linked to passenger accounts.'})
            if (user.email or '').strip().lower() != email:
                raise ValidationError({'detail': 'The Google email must match your ZUGU account email.'})
            if not user.phone_number_verified_at:
                raise ValidationError({'detail': 'Verify your phone number before linking Google.'})
            if user.google_id and user.google_id != google_id:
                raise ValidationError({'detail': 'A different Google account is already linked.'})
            user.google_id = google_id
            user.save(update_fields=['google_id'])
            return self._token_response(user, status_code=200)

        # Never silently link by matching email: the user must first sign in
        # to the existing account and explicitly link Google.
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({
                'detail': 'An account already uses this email. Sign in to that account first, then link Google from your profile.'
            })

        phone_number = request.data.get('phone_number')
        verification_code = request.data.get('verification_code')
        if not phone_number or not verification_code:
            return Response({
                'success': False,
                'requires_phone_verification': True,
                'message': 'Enter your phone number and verify it with the OTP sent by ZUGU.',
                'email': email,
            }, status=status.HTTP_200_OK)

        try:
            user = create_google_passenger(
                identity=identity,
                phone_number=phone_number,
                verification_code=verification_code,
            )
        except GoogleAuthenticationError as exc:
            raise ValidationError({'detail': str(exc)}) from exc
        except IntegrityError as exc:
            raise ValidationError({'detail': 'This phone number or Google account is already registered.'}) from exc

        return self._token_response(user, status_code=201)

    @staticmethod
    def _token_response(user, status_code):
        refresh = ZuguTokenSerializer.get_token(user)
        return Response({
            'success': True,
            'message': 'Google authentication successful.',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'phone_number': user.phone_number,
                'role': user.role,
                'is_verified': user.is_verified,
                'phone_number_verified': bool(user.phone_number_verified_at),
            },
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }, status=status_code)
