from django.shortcuts import render
from rest_framework.exceptions import NotFound
from .serializers import RiderProfileSerializer
from accounts.serializers import UserRegistrationSerializer
from rest_framework.exceptions import NotFound
from .serializers import RiderProfileUpdateSerializer

# Create your views here.
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

from .models import RiderProfile
from .serializers import RiderRegistrationSerializer
from rest_framework import status
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.utils import timezone
from django.utils.dateparse import parse_date
import io
import base64
from decimal import Decimal

from .models import Motorcycle, RiderDocument, Verification, EmergencyContact, RiderAccountAction
from .serializers import (
    MotorcycleCreateSerializer, MotorcycleDetailSerializer, MotorcycleUpdateSerializer,
    RiderDocumentSerializer, EmergencyContactSerializer
)
from .permissions import IsRider, IsVerifiedRider, IsZuguAdmin, IsRiderOwner
from .services import submit_for_verification, approve_rider, reject_rider


class RiderApplicationRegistrationView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @transaction.atomic
    def post(self, request):
        user_serializer = UserRegistrationSerializer(
            data=request.data,
            context={'request': request, 'allow_rider_application': True}
        )
        user_serializer.is_valid(raise_exception=True)
        if user_serializer.validated_data.get('role') != 'RIDER':
            raise serializers.ValidationError({'role': 'This endpoint is only for rider applications.'})

        required_fields = [
            'national_id', 'date_of_birth', 'address', 'district',
            'registration_number', 'make', 'ownership_type'
        ]
        missing = [field for field in required_fields if not request.data.get(field)]
        if missing:
            raise serializers.ValidationError({field: 'This field is required.' for field in missing})
        if not request.FILES.get('motorcycle_photo'):
            raise serializers.ValidationError({'motorcycle_photo': 'A clear motorcycle photo is required.'})
        if RiderProfile.objects.filter(national_id=request.data['national_id'].strip()).exists():
            raise serializers.ValidationError({'national_id': 'This National ID is already registered.'})
        parsed_dob = parse_date(request.data['date_of_birth'])
        if not parsed_dob:
            raise serializers.ValidationError({'date_of_birth': 'Enter a valid date in YYYY-MM-DD format.'})

        document_files = {
            'NATIONAL_ID': request.FILES.get('national_id_document'),
            'DRIVING_PERMIT': request.FILES.get('driving_permit_document'),
            'MOTORCYCLE_LOGBOOK': request.FILES.get('motorcycle_logbook_document'),
        }
        missing_documents = [kind for kind, file in document_files.items() if not file]
        if missing_documents:
            raise serializers.ValidationError({
                'documents': f"Upload all required documents: {', '.join(missing_documents)}."
            })

        user = user_serializer.save()
        rider = RiderProfile.objects.create(
            user=user,
            national_id=request.data['national_id'].strip(),
            date_of_birth=parsed_dob,
            address=request.data['address'].strip(),
            district=request.data['district'].strip(),
            emergency_contact_name=request.data.get('emergency_contact_name', '').strip(),
            emergency_contact_phone=request.data.get('emergency_contact_phone', '').strip(),
        )

        motorcycle_data = {
            'registration_number': request.data['registration_number'],
            'make': request.data['make'],
            'model': request.data.get('model', ''),
            'color': request.data.get('color', ''),
            'ownership_type': request.data['ownership_type'],
            'photo': request.FILES['motorcycle_photo'],
            'is_primary': True,
        }
        motorcycle_serializer = MotorcycleCreateSerializer(data=motorcycle_data)
        motorcycle_serializer.is_valid(raise_exception=True)
        motorcycle_serializer.save(rider=rider)

        document_numbers = {
            'NATIONAL_ID': request.data.get('national_id', ''),
            'DRIVING_PERMIT': request.data.get('driving_permit_number', ''),
            'MOTORCYCLE_LOGBOOK': request.data.get('logbook_number', ''),
        }
        for document_type, document_file in document_files.items():
            document_serializer = RiderDocumentSerializer(data={
                'document_type': document_type,
                'document_number': document_numbers[document_type],
                'document_file': document_file,
            })
            document_serializer.is_valid(raise_exception=True)
            document_serializer.save(rider=rider)

        submit_for_verification(rider)
        return Response({
            'success': True,
            'message': 'Your rider application has been submitted to ZUGU for verification.',
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'phone_number': user.phone_number,
                'role': user.role,
                'is_verified': user.is_verified,
            },
            'data': {
                'rider_id': rider.id,
                'status': rider.status,
                'motorcycle_registration': motorcycle_serializer.instance.registration_number,
            }
        }, status=status.HTTP_201_CREATED)


class RiderRegistrationView(generics.CreateAPIView):
    serializer_class = RiderRegistrationSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rider = serializer.save()
        headers = self.get_success_headers(serializer.data)
        return Response({
            "success": True,
            "message": "Rider profile registered successfully.",
            "data": serializer.data
        }, status=status.HTTP_201_CREATED, headers=headers)





class MyRiderProfileView(generics.RetrieveAPIView):
    serializer_class = RiderProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        user = self.request.user

        if user.role != 'RIDER':
            raise NotFound("Rider profile not found.")

        try:
            return RiderProfile.objects.prefetch_related(
                'motorcycles'
            ).get(user=user)

        except RiderProfile.DoesNotExist:
            raise NotFound("You have not registered a rider profile.")


class UpdateRiderProfileView(generics.UpdateAPIView):
    serializer_class = RiderProfileUpdateSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        user = self.request.user

        if user.role != 'RIDER':
            raise NotFound("Rider profile not found.")

        try:
            return RiderProfile.objects.get(user=user)

        except RiderProfile.DoesNotExist:
            raise NotFound("You have not registered a rider profile.")


def get_rider_profile(request):
    if getattr(request.user, 'role', None) != 'RIDER':
        raise NotFound("Rider profile not found.")
    try:
        return request.user.rider_profile
    except RiderProfile.DoesNotExist:
        raise NotFound("You have not registered a rider profile.")


class MotorcycleListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsRider]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return Motorcycle.objects.filter(rider=get_rider_profile(self.request)).order_by('-is_primary', '-created_at')

    def get_serializer_class(self):
        return MotorcycleCreateSerializer if self.request.method == 'POST' else MotorcycleDetailSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response({
            "success": True,
            "message": "Motorcycle registered successfully.",
            "data": MotorcycleDetailSerializer(serializer.instance).data
        }, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def perform_create(self, serializer):
        rider = get_rider_profile(self.request)
        if serializer.validated_data.get('is_primary', False):
            rider.motorcycles.update(is_primary=False)
        serializer.save(rider=rider)


class MotorcycleDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsRider, IsRiderOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return Motorcycle.objects.filter(rider=get_rider_profile(self.request))

    def get_serializer_class(self):
        if self.request.method in ('PUT', 'PATCH'):
            return MotorcycleUpdateSerializer
        return MotorcycleDetailSerializer

    @transaction.atomic
    def perform_update(self, serializer):
        motorcycle = serializer.instance
        if serializer.validated_data.get('is_primary', motorcycle.is_primary):
            motorcycle.rider.motorcycles.exclude(pk=motorcycle.pk).update(is_primary=False)
        serializer.save()

    @transaction.atomic
    def perform_destroy(self, instance):
        if instance.is_primary:
            raise serializers.ValidationError({"detail": "The primary motorcycle cannot be deleted."})
        if instance.is_verified:
            raise serializers.ValidationError({"detail": "A verified motorcycle cannot be deleted."})
        instance.delete()


class SetPrimaryMotorcycleView(APIView):
    permission_classes = [IsRider]

    @transaction.atomic
    def patch(self, request, pk):
        rider = get_rider_profile(request)
        motorcycle = Motorcycle.objects.filter(rider=rider, pk=pk).first()
        if not motorcycle:
            raise NotFound("Motorcycle not found.")
        rider.motorcycles.update(is_primary=False)
        motorcycle.is_primary = True
        motorcycle.save(update_fields=['is_primary'])
        return Response({"success": True, "message": "Primary motorcycle updated.", "data": MotorcycleDetailSerializer(motorcycle).data})


class RiderDocumentListCreateView(generics.ListCreateAPIView):
    serializer_class = RiderDocumentSerializer
    permission_classes = [IsRider]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return RiderDocument.objects.filter(rider=get_rider_profile(self.request)).order_by('-uploaded_at')

    def perform_create(self, serializer):
        rider = get_rider_profile(self.request)
        duplicate_pending = rider.documents.filter(
            document_type=serializer.validated_data['document_type'],
            status='PENDING'
        ).exists()
        if duplicate_pending:
            raise serializers.ValidationError({"document_type": "A pending document of this type already exists."})
        serializer.save(rider=rider)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response({
            "success": True,
            "message": "Document submitted successfully.",
            "data": RiderDocumentSerializer(serializer.instance).data
        }, status=status.HTTP_201_CREATED)


class RiderDocumentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = RiderDocumentSerializer
    permission_classes = [IsRider, IsRiderOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return RiderDocument.objects.filter(rider=get_rider_profile(self.request))


class ProtectedDocumentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        document = RiderDocument.objects.select_related('rider__user').filter(pk=pk).first()
        if not document:
            raise Http404
        authorized = request.user.role == 'ADMIN' or request.user.is_staff or document.rider.user_id == request.user.id
        if not authorized:
            raise Http404
        try:
            return FileResponse(document.document_file.open('rb'), filename=document.document_file.name.rsplit('/', 1)[-1])
        except FileNotFoundError:
            raise Http404


class EmergencyContactListCreateView(generics.ListCreateAPIView):
    serializer_class = EmergencyContactSerializer
    permission_classes = [IsRider]

    def get_queryset(self):
        return EmergencyContact.objects.filter(rider=get_rider_profile(self.request)).order_by('-is_primary', '-created_at')

    @transaction.atomic
    def perform_create(self, serializer):
        rider = get_rider_profile(self.request)
        if serializer.validated_data.get('is_primary'):
            rider.emergency_contacts.update(is_primary=False)
        serializer.save(rider=rider)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response({
            "success": True,
            "message": "Emergency contact added successfully.",
            "data": EmergencyContactSerializer(serializer.instance).data
        }, status=status.HTTP_201_CREATED)


class EmergencyContactDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EmergencyContactSerializer
    permission_classes = [IsRider, IsRiderOwner]

    def get_queryset(self):
        return EmergencyContact.objects.filter(rider=get_rider_profile(self.request))

    @transaction.atomic
    def perform_update(self, serializer):
        contact = serializer.instance
        if serializer.validated_data.get('is_primary', contact.is_primary):
            contact.rider.emergency_contacts.exclude(pk=contact.pk).update(is_primary=False)
        serializer.save()


class SubmitVerificationView(APIView):
    permission_classes = [IsRider]

    def post(self, request):
        rider = get_rider_profile(request)
        if rider.status == 'VERIFIED':
            return Response({"success": False, "message": "Rider is already verified."}, status=400)
        try:
            submit_for_verification(rider)
        except ValueError as exc:
            return Response({"success": False, "message": str(exc)}, status=400)
        return Response({"success": True, "message": "Profile submitted for verification.", "data": {"status": rider.status}})


class VerificationStatusView(APIView):
    permission_classes = [IsRider]

    def get(self, request):
        rider = get_rider_profile(request)
        history = list(rider.verifications.values('decision', 'comments', 'verified_by__username', 'verified_at').order_by('-verified_at'))
        return Response({
            "success": True,
            "message": "Verification status retrieved.",
            "data": {"status": rider.status, "account_status": rider.account_status, "history": history}
        })


class PendingRidersView(generics.ListAPIView):
    permission_classes = [IsZuguAdmin]

    def get_queryset(self):
        return RiderProfile.objects.filter(status='UNDER_REVIEW').select_related('user').prefetch_related('motorcycles', 'documents')

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        data = [{
            "id": rider.id,
            "username": rider.user.username,
            "phone_number": rider.user.phone_number,
            "district": rider.district,
            "status": rider.status,
            "registration_date": rider.registration_date,
        } for rider in queryset]
        return Response({"success": True, "message": "Pending riders retrieved.", "data": data})


class AdminRiderDetailView(APIView):
    permission_classes = [IsZuguAdmin]

    def get(self, request, pk):
        rider = RiderProfile.objects.select_related('user').prefetch_related('motorcycles', 'documents', 'verifications').filter(pk=pk).first()
        if not rider:
            raise NotFound("Rider not found.")
        data = RiderProfileSerializer(rider).data
        data["account_status"] = rider.account_status
        data["motorcycle_photos"] = [
            {"id": bike.id, "photo": request.build_absolute_uri(bike.photo.url) if bike.photo else None}
            for bike in rider.motorcycles.all()
        ]
        data["history"] = list(rider.verifications.values('decision', 'comments', 'verified_by__username', 'verified_at'))
        return Response({"success": True, "message": "Rider retrieved.", "data": data})


class AdminRiderDecisionView(APIView):
    permission_classes = [IsZuguAdmin]

    def _get_rider(self, pk):
        rider = RiderProfile.objects.select_related('user').filter(pk=pk).first()
        if not rider:
            raise NotFound("Rider not found.")
        return rider

    @transaction.atomic
    def post(self, request, pk, action):
        rider = self._get_rider(pk)
        reason = request.data.get('reason', '').strip()
        if action == 'approve':
            try:
                approve_rider(rider, request.user)
            except ValueError as exc:
                return Response({"success": False, "message": str(exc)}, status=400)
            message = "Rider approved."
        elif action == 'reject':
            if not reason:
                return Response({"success": False, "message": "A rejection reason is required."}, status=400)
            reject_rider(rider, request.user, reason)
            message = "Rider rejected."
        elif action in ('suspend', 'reinstate', 'deactivate'):
            if action in ('suspend', 'deactivate') and not reason:
                return Response({"success": False, "message": "A reason is required."}, status=400)
            mapping = {
                'suspend': ('SUSPENDED', 'SUSPENDED'),
                'reinstate': ('ACTIVE', 'REINSTATED'),
                'deactivate': ('DEACTIVATED', 'DEACTIVATED'),
            }
            account_status, account_action = mapping[action]
            rider.account_status = account_status
            if action == 'suspend':
                rider.status = 'SUSPENDED'
            elif action == 'reinstate':
                if rider.status == 'SUSPENDED':
                    rider.status = 'PENDING'
            rider.save(update_fields=['account_status', 'status', 'updated_at'])
            RiderAccountAction.objects.create(
                rider=rider,
                action=account_action,
                reason=reason or 'Account reinstated.',
                performed_by=request.user
            )
            from notifications.services.notification_service import schedule_notification
            if action in ('suspend', 'deactivate'):
                schedule_notification(
                    rider.user,
                    title='Rider account status updated',
                    message='Your rider account has been suspended. Contact ZUGU support if you need assistance.',
                    notification_type='ACCOUNT_SUSPENDED',
                    priority='HIGH',
                    deduplication_key=f'rider-account:{rider.pk}:{account_action.lower()}:{rider.account_actions.count()}',
                )
            else:
                schedule_notification(
                    rider.user,
                    title='Rider account reinstated',
                    message='Your rider account has been reinstated.',
                    notification_type='ACCOUNT_REINSTATED',
                    deduplication_key=f'rider-account:{rider.pk}:reinstated:{rider.account_actions.count()}',
                )
            message = f"Rider account {action}d."
        else:
            raise Http404
        return Response({"success": True, "message": message, "data": {"status": rider.status, "account_status": rider.account_status}})


class AdminDocumentReviewView(APIView):
    permission_classes = [IsZuguAdmin]

    def post(self, request, pk, decision):
        document = RiderDocument.objects.select_related('rider').filter(pk=pk).first()
        if not document:
            raise NotFound("Document not found.")
        if decision == 'approve':
            document.status = 'APPROVED'
            document.rejection_reason = ''
        elif decision == 'reject':
            reason = request.data.get('reason', '').strip()
            if not reason:
                return Response({"success": False, "message": "A rejection reason is required."}, status=400)
            document.status = 'REJECTED'
            document.rejection_reason = reason
        else:
            raise Http404
        document.reviewed_by = request.user
        document.reviewed_at = timezone.now()
        document.save(update_fields=['status', 'rejection_reason', 'reviewed_by', 'reviewed_at'])
        return Response({"success": True, "message": f"Document {decision}d.", "data": RiderDocumentSerializer(document).data})


class AccountStatusView(APIView):
    permission_classes = [IsRider]

    def get(self, request):
        rider = get_rider_profile(request)
        history = list(rider.account_actions.values('action', 'reason', 'performed_by__username', 'created_at').order_by('-created_at'))
        return Response({"success": True, "message": "Account status retrieved.", "data": {"account_status": rider.account_status, "history": history}})


class RiderDashboardView(APIView):
    permission_classes = [IsRider]

    def get(self, request):
        rider = get_rider_profile(request)
        motorcycles = rider.motorcycles.all()
        documents = rider.documents.all()
        primary = motorcycles.filter(is_primary=True).first()
        profile_photo = rider.user.profile_photo.url if rider.user.profile_photo else None
        progress = {
            "profile": bool(rider.address and rider.district and rider.date_of_birth),
            "motorcycle": motorcycles.exists(),
            "documents": documents.filter(status='APPROVED').count() >= 3,
            "verification": rider.status,
        }
        data = {
            "rider_name": rider.user.get_full_name() or rider.user.username,
            "profile_photo": profile_photo,
            "zugu_id": rider.zugu_id,
            "verification_status": rider.status,
            "account_status": rider.account_status,
            "motorcycle_count": motorcycles.count(),
            "primary_motorcycle": MotorcycleDetailSerializer(primary).data if primary else None,
            "document_count": documents.count(),
            "pending_documents": documents.filter(status='PENDING').count(),
            "rejected_documents": documents.filter(status='REJECTED').count(),
            "verification_progress": progress,
            "registration_date": rider.registration_date,
            "notifications": list(rider.verifications.values('decision', 'comments', 'verified_at').order_by('-verified_at')[:5]),
        }
        return Response({"success": True, "message": "Dashboard retrieved.", "data": data})


class RiderIdentificationView(APIView):
    permission_classes = [IsVerifiedRider]

    def get(self, request):
        rider = get_rider_profile(request)
        if not rider.zugu_id:
            from .services import generate_zugu_id
            generate_zugu_id(rider)
        return Response({"success": True, "message": "Rider identification retrieved.", "data": {"zugu_id": rider.zugu_id}})


class RiderQrCodeView(APIView):
    permission_classes = [IsVerifiedRider]

    def get(self, request):
        rider = get_rider_profile(request)
        if not rider.zugu_id:
            from .services import generate_zugu_id
            generate_zugu_id(rider)
        try:
            import qrcode
            public_path = f"/api/riders/public/{rider.zugu_id}/"
            public_url = request.build_absolute_uri(public_path)
            image = qrcode.make(public_url)
            buffer = io.BytesIO()
            image.save(buffer, format='PNG')
            return Response({
                "success": True,
                "message": "QR code generated.",
                "data": {
                    "zugu_id": rider.zugu_id,
                    "content": public_url,
                    "qr_code": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode('ascii')
                }
            })
        except ImportError:
            return Response({
                "success": False,
                "message": "QR code generation requires the 'qrcode' package."
            }, status=503)


class PublicRiderIdentificationView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, zugu_id):
        rider = RiderProfile.objects.select_related('user').prefetch_related('motorcycles').filter(
            zugu_id=zugu_id,
            status='VERIFIED',
            account_status='ACTIVE'
        ).first()
        if not rider:
            raise NotFound("Verified rider not found.")
        primary = rider.motorcycles.filter(is_primary=True).first()
        data = {
            "zugu_id": rider.zugu_id,
            "display_name": rider.user.get_full_name() or rider.user.username,
            "profile_photo": request.build_absolute_uri(rider.user.profile_photo.url) if rider.user.profile_photo else None,
            "verification_status": rider.status,
            "account_status": rider.account_status,
            "motorcycle": {
                "registration_number": primary.registration_number if primary else None,
                "make": primary.make if primary else None,
                "model": primary.model if primary else None,
                "photo": request.build_absolute_uri(primary.photo.url) if primary and primary.photo else None,
            } if primary else None,
        }
        return Response({"success": True, "message": "Public rider identification retrieved.", "data": data})

class RiderAvailabilityView(APIView):
    permission_classes = [IsRider]

    def patch(self, request):
        rider = get_rider_profile(request)
        online = request.data.get('is_online')
        if not isinstance(online, bool):
            return Response({'success': False, 'message': 'is_online must be true or false.'}, status=400)
        if online and (
            rider.status != 'VERIFIED'
            or rider.account_status != 'ACTIVE'
            or not rider.motorcycles.filter(is_verified=True).exists()
        ):
            return Response({'success': False, 'message': 'Only verified, active riders with a verified motorcycle can go online.'}, status=403)
        if not online:
            from trips.models import Trip
            if Trip.objects.filter(rider=rider, status__in=('ACCEPTED', 'ARRIVED', 'IN_PROGRESS')).exists():
                return Response({'success': False, 'message': 'Finish or cancel your active trip before going offline.'}, status=400)
        rider.is_online = online
        rider.save(update_fields=['is_online', 'updated_at'])
        return Response({'success': True, 'message': 'You are now online.' if online else 'You are now offline.', 'data': {'is_online': rider.is_online}})


class RiderLocationUpdateView(APIView):
    permission_classes = [IsRider]

    def post(self, request):
        rider = get_rider_profile(request)
        try:
            latitude = Decimal(str(request.data.get('latitude')))
            longitude = Decimal(str(request.data.get('longitude')))
        except Exception:
            return Response({'success': False, 'message': 'Valid latitude and longitude are required.'}, status=400)
        if latitude < -90 or latitude > 90 or longitude < -180 or longitude > 180:
            return Response({'success': False, 'message': 'Coordinates are outside valid ranges.'}, status=400)
        rider.last_latitude = latitude
        rider.last_longitude = longitude
        rider.last_location_at = timezone.now()
        rider.save(update_fields=['last_latitude', 'last_longitude', 'last_location_at', 'updated_at'])
        return Response({'success': True, 'message': 'Rider location updated.'})
