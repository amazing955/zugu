from django.db import transaction
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import AnonRateThrottle

from .models import (
    PassengerProfile,
    PassengerEmergencyContact,
    PassengerVerification,
    PassengerDocument,
    PassengerAccountAction,
)
from .permissions import IsPassenger, IsPassengerOwner, IsAdminOrAuthorizedStaff
from .serializers import (
    PassengerProfileSerializer,
    PassengerProfileCreateSerializer,
    PassengerProfileUpdateSerializer,
    PassengerEmergencyContactSerializer,
    PassengerDocumentSerializer,
)
from .services.passenger_service import create_passenger_profile, profile_completion
from .services.verification_service import approve_passenger, reject_passenger


def own_passenger(request):
    try:
        return request.user.passenger_profile
    except PassengerProfile.DoesNotExist:
        return None


def update_profile_completion(passenger):
    passenger.profile_completed = profile_completion(passenger)['is_complete']
    passenger.save(update_fields=['profile_completed', 'updated_at'])


class PassengerProfileCreateView(generics.CreateAPIView):
    serializer_class = PassengerProfileCreateSerializer
    permission_classes = [IsPassenger]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            passenger = create_passenger_profile(request.user, serializer.validated_data)
        except ValueError as exc:
            return Response({'success': False, 'message': str(exc)}, status=400)
        update_profile_completion(passenger)
        PassengerVerification.objects.create(passenger=passenger, status='PENDING')
        return Response({
            'success': True,
            'message': 'Passenger profile created successfully.',
            'data': PassengerProfileSerializer(passenger).data,
        }, status=201)


class PassengerProfileMeView(generics.RetrieveAPIView):
    serializer_class = PassengerProfileSerializer
    permission_classes = [IsPassenger]

    def get_object(self):
        passenger = own_passenger(self.request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        return passenger


class PassengerProfileUpdateView(generics.UpdateAPIView):
    serializer_class = PassengerProfileUpdateSerializer
    permission_classes = [IsPassenger]

    def get_object(self):
        passenger = own_passenger(self.request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        return passenger

    def perform_update(self, serializer):
        passenger = serializer.save()
        update_profile_completion(passenger)


class PassengerProfileCompletionView(APIView):
    permission_classes = [IsPassenger]

    def get(self, request):
        passenger = own_passenger(request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        data = profile_completion(passenger)
        return Response({'success': True, 'message': 'Profile completion retrieved.', 'data': data})


class PassengerEmergencyContactListCreateView(generics.ListCreateAPIView):
    serializer_class = PassengerEmergencyContactSerializer
    permission_classes = [IsPassenger]

    def get_queryset(self):
        passenger = own_passenger(self.request)
        if not passenger:
            return PassengerEmergencyContact.objects.none()
        return passenger.emergency_contacts.all().order_by('-is_primary', '-created_at')

    @transaction.atomic
    def perform_create(self, serializer):
        passenger = own_passenger(self.request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        if not passenger.emergency_contacts.exists():
            serializer.save(passenger=passenger, is_primary=True)
        else:
            if serializer.validated_data.get('is_primary'):
                passenger.emergency_contacts.update(is_primary=False)
            serializer.save(passenger=passenger)
        update_profile_completion(passenger)

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        return Response({'success': True, 'message': 'Emergency contact added.', 'data': response.data}, status=201)


class PassengerEmergencyContactDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PassengerEmergencyContactSerializer
    permission_classes = [IsPassenger, IsPassengerOwner]

    def get_queryset(self):
        passenger = own_passenger(self.request)
        if not passenger:
            return PassengerEmergencyContact.objects.none()
        return passenger.emergency_contacts.all()

    @transaction.atomic
    def perform_update(self, serializer):
        contact = serializer.instance
        if serializer.validated_data.get('is_primary', contact.is_primary):
            contact.passenger.emergency_contacts.exclude(pk=contact.pk).update(is_primary=False)
        serializer.save()
        update_profile_completion(contact.passenger)

    @transaction.atomic
    def perform_destroy(self, instance):
        passenger = instance.passenger
        was_primary = instance.is_primary
        instance.delete()
        if was_primary:
            replacement = passenger.emergency_contacts.first()
            if replacement:
                replacement.is_primary = True
                replacement.save(update_fields=['is_primary'])
        update_profile_completion(passenger)


class SetPrimaryEmergencyContactView(APIView):
    permission_classes = [IsPassenger]

    @transaction.atomic
    def post(self, request, pk):
        passenger = own_passenger(request)
        contact = PassengerEmergencyContact.objects.filter(passenger=passenger, pk=pk).first()
        if not contact:
            raise Http404
        passenger.emergency_contacts.update(is_primary=False)
        contact.is_primary = True
        contact.save(update_fields=['is_primary'])
        return Response({
            'success': True,
            'message': 'Primary emergency contact updated.',
            'data': PassengerEmergencyContactSerializer(contact).data,
        })


class PassengerDocumentListCreateView(generics.ListCreateAPIView):
    serializer_class = PassengerDocumentSerializer
    permission_classes = [IsPassenger]
    parser_classes = None

    def get_parsers(self):
        from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
        return [parser() for parser in (MultiPartParser, FormParser, JSONParser)]

    def get_queryset(self):
        passenger = own_passenger(self.request)
        if not passenger:
            return PassengerDocument.objects.none()
        return passenger.documents.all().order_by('-uploaded_at')

    def perform_create(self, serializer):
        passenger = own_passenger(self.request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        if passenger.account_status != 'ACTIVE':
            raise PermissionDenied("Passenger account is not active.")
        serializer.save(passenger=passenger)

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        return Response({'success': True, 'message': 'Verification document uploaded.', 'data': response.data}, status=201)


class PassengerDocumentDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = PassengerDocumentSerializer
    permission_classes = [IsPassenger, IsPassengerOwner]
    parser_classes = None

    def get_parsers(self):
        from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
        return [parser() for parser in (MultiPartParser, FormParser, JSONParser)]

    def get_queryset(self):
        passenger = own_passenger(self.request)
        if not passenger:
            return PassengerDocument.objects.none()
        return passenger.documents.all()

    def perform_destroy(self, instance):
        if instance.status != 'PENDING':
            raise serializers.ValidationError({"detail": "Only pending documents can be deleted."})
        instance.delete()


class ProtectedPassengerDocumentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        document = PassengerDocument.objects.select_related('passenger__user').filter(pk=pk).first()
        if not document:
            raise Http404
        authorized = (
            request.user.is_staff
            or request.user.is_superuser
            or document.passenger.user_id == request.user.id
        )
        if not authorized:
            raise Http404
        try:
            return FileResponse(document.document_file.open('rb'), filename=document.document_file.name.rsplit('/', 1)[-1])
        except FileNotFoundError:
            raise Http404


class PassengerVerificationStatusView(APIView):
    permission_classes = [IsPassenger]

    def get(self, request):
        passenger = own_passenger(request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        latest = passenger.verification_history.order_by('-submitted_at', '-pk').first()
        history = passenger.verification_history.values(
            'status', 'submitted_at', 'reviewed_at',
            'review_comments', 'rejection_reason',
            'reviewed_by__username'
        ).order_by('-submitted_at')
        return Response({
            'success': True,
            'message': 'Verification status retrieved.',
            'data': {
                'status': latest.status if latest else 'PENDING',
                'history': list(history),
            },
        })


class PassengerAccountStatusView(APIView):
    permission_classes = [IsPassenger]

    def get(self, request):
        passenger = own_passenger(request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        history = passenger.account_actions.values(
            'action', 'reason', 'performed_by__username', 'created_at'
        ).order_by('-created_at')
        return Response({
            'success': True,
            'message': 'Account status retrieved.',
            'data': {'account_status': passenger.account_status, 'history': list(history)},
        })


class PassengerDashboardView(APIView):
    permission_classes = [IsPassenger]

    def get(self, request):
        passenger = own_passenger(request)
        if not passenger:
            raise NotFound("Passenger profile not found.")
        latest_verification = passenger.verification_history.order_by('-submitted_at', '-pk').first()
        primary_contact = passenger.emergency_contacts.filter(is_primary=True).first()
        completion = profile_completion(passenger)
        primary_data = (
            PassengerEmergencyContactSerializer(primary_contact).data
            if primary_contact else None
        )
        return Response({
            'success': True,
            'message': 'Passenger dashboard retrieved.',
            'passenger': {
                'passenger_id': passenger.passenger_id,
                'full_name': passenger.user.get_full_name() or passenger.user.username,
                'profile_photo': request.build_absolute_uri(passenger.user.profile_photo.url) if passenger.user.profile_photo else None,
                'verification_status': latest_verification.status if latest_verification else 'PENDING',
                'account_status': passenger.account_status,
            },
            'profile_completion': completion,
            'emergency_contacts': {
                'total': passenger.emergency_contacts.count(),
                'primary_contact': primary_data,
            },
            'statistics': {
                'total_trips': 0,
                'completed_trips': 0,
                'reported_incidents': 0,
            },
            'recent_activity': [],
            'registration_date': passenger.created_at,
        })


class PublicPassengerThrottle(AnonRateThrottle):
    rate = '10/hour'


class PublicPassengerIdentificationView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PublicPassengerThrottle]

    def get(self, request, passenger_id):
        passenger = PassengerProfile.objects.select_related('user').filter(
            passenger_id=passenger_id,
            account_status='ACTIVE',
        ).first()
        if not passenger:
            raise Http404
        latest = passenger.verification_history.order_by('-submitted_at', '-pk').first()
        return Response({
            'success': True,
            'message': 'Public passenger identification retrieved.',
            'data': {
                'passenger_id': passenger.passenger_id,
                'display_name': passenger.user.get_full_name() or passenger.user.username,
                'verification_status': latest.status if latest else 'PENDING',
                'account_status': passenger.account_status,
            },
        })


class PendingPassengerVerificationsView(generics.ListAPIView):
    permission_classes = [IsAdminOrAuthorizedStaff]

    def get_queryset(self):
        return PassengerProfile.objects.filter(
            verification_history__status__in=['PENDING', 'UNDER_REVIEW']
        ).distinct().select_related('user').prefetch_related(
            'verification_history', 'documents'
        )

    def list(self, request, *args, **kwargs):
        data = [{
            'id': passenger.id,
            'passenger_id': passenger.passenger_id,
            'username': passenger.user.username,
            'district': passenger.district,
            'account_status': passenger.account_status,
        } for passenger in self.get_queryset()]
        return Response({'success': True, 'message': 'Pending passenger verifications retrieved.', 'data': data})


class AdminPassengerVerificationDetailView(APIView):
    permission_classes = [IsAdminOrAuthorizedStaff]

    def get(self, request, pk):
        passenger = PassengerProfile.objects.select_related('user').prefetch_related(
            'documents', 'verification_history'
        ).filter(pk=pk).first()
        if not passenger:
            raise Http404
        latest = passenger.verification_history.order_by('-submitted_at', '-pk').first()
        documents = PassengerDocumentSerializer(passenger.documents.all(), many=True).data
        return Response({
            'success': True,
            'message': 'Passenger verification details retrieved.',
            'data': {
                'profile': PassengerProfileSerializer(passenger).data,
                'latest_status': latest.status if latest else 'PENDING',
                'documents': documents,
                'history': list(passenger.verification_history.values(
                    'status', 'submitted_at', 'reviewed_at',
                    'review_comments', 'rejection_reason', 'reviewed_by__username'
                ).order_by('-submitted_at')),
            },
        })


class AdminPassengerVerificationDecisionView(APIView):
    permission_classes = [IsAdminOrAuthorizedStaff]

    def post(self, request, pk, action):
        passenger = PassengerProfile.objects.select_related('user').filter(pk=pk).first()
        if not passenger:
            raise Http404
        if action == 'approve':
            try:
                approve_passenger(passenger, request.user, request.data.get('comments', ''))
            except ValueError as exc:
                return Response({'success': False, 'message': str(exc)}, status=400)
            message = 'Passenger approved.'
        elif action == 'reject':
            reason = request.data.get('reason', '').strip()
            if not reason:
                return Response({'success': False, 'message': 'A rejection reason is required.'}, status=400)
            reject_passenger(passenger, request.user, reason)
            message = 'Passenger rejected.'
        else:
            raise Http404
        latest = passenger.verification_history.order_by('-submitted_at', '-pk').first()
        return Response({
            'success': True,
            'message': message,
            'data': {'status': latest.status},
        })


class AdminPassengerDocumentDecisionView(APIView):
    permission_classes = [IsAdminOrAuthorizedStaff]

    def post(self, request, pk, action):
        document = PassengerDocument.objects.select_related('passenger').filter(pk=pk).first()
        if not document:
            raise Http404
        if action == 'approve':
            document.status = 'APPROVED'
            document.rejection_reason = ''
        elif action == 'reject':
            reason = request.data.get('reason', '').strip()
            if not reason:
                return Response({'success': False, 'message': 'A rejection reason is required.'}, status=400)
            document.status = 'REJECTED'
            document.rejection_reason = reason
        else:
            raise Http404
        document.reviewed_by = request.user
        document.reviewed_at = timezone.now()
        document.save(update_fields=['status', 'rejection_reason', 'reviewed_by', 'reviewed_at'])
        return Response({
            'success': True,
            'message': f'Passenger document {action}d.',
            'data': PassengerDocumentSerializer(document).data,
        })


class AdminPassengerAccountActionView(APIView):
    permission_classes = [IsAdminOrAuthorizedStaff]

    @transaction.atomic
    def post(self, request, pk, action):
        passenger = PassengerProfile.objects.select_related('user').filter(pk=pk).first()
        if not passenger:
            raise Http404
        reason = request.data.get('reason', '').strip()
        if action in ('suspend', 'restrict') and not reason:
            return Response({'success': False, 'message': 'A reason is required.'}, status=400)
        mapping = {
            'suspend': ('SUSPENDED', 'SUSPENDED'),
            'reinstate': ('ACTIVE', 'REINSTATED'),
            'restrict': ('RESTRICTED', 'RESTRICTED'),
        }
        if action not in mapping:
            raise Http404
        passenger.account_status, account_action = mapping[action]
        passenger.save(update_fields=['account_status', 'updated_at'])
        PassengerAccountAction.objects.create(
            passenger=passenger,
            action=account_action,
            reason=reason or 'Passenger account reinstated.',
            performed_by=request.user,
        )
        from notifications.services.notification_service import schedule_notification
        if action in ('suspend', 'restrict'):
            schedule_notification(
                passenger.user,
                title='Passenger account status updated',
                message='Your account has been suspended. Contact ZUGU support if you need assistance.',
                notification_type='ACCOUNT_SUSPENDED',
                priority='HIGH',
                deduplication_key=f'passenger-account:{passenger.pk}:{account_action.lower()}:{passenger.account_actions.count()}',
            )
        else:
            schedule_notification(
                passenger.user,
                title='Passenger account reinstated',
                message='Your passenger account has been reinstated.',
                notification_type='ACCOUNT_REINSTATED',
                deduplication_key=f'passenger-account:{passenger.pk}:reinstated:{passenger.account_actions.count()}',
            )
        return Response({
            'success': True,
            'message': f'Passenger account {action}d.',
            'data': {'account_status': passenger.account_status},
        })
