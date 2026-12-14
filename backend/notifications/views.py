from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import Http404
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, inline_serializer

from .models import DeviceToken, Notification, NotificationDelivery, NotificationPreference
from .permissions import IsAuthorizedNotificationAdmin
from .serializers import (
    AnnouncementSerializer,
    DeviceTokenInputSerializer,
    DeviceTokenResponseSerializer,
    DeviceTokenSerializer,
    NotificationPreferenceSerializer,
    NotificationResponseSerializer,
    NotificationSerializer,
    NotificationStatisticsResponseSerializer,
    ReadAllResponseSerializer,
    UnreadCountResponseSerializer,
)
from .services.notification_service import create_notification, mark_notification_as_read

User = get_user_model()


class NotificationPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = NotificationPagination

    def get_queryset(self):
        queryset = Notification.objects.filter(recipient=self.request.user)
        archived = self.request.query_params.get('archived', 'false').lower()
        queryset = queryset.filter(is_archived=archived in ('true', '1'))
        notification_type = self.request.query_params.get('type')
        if notification_type:
            queryset = queryset.filter(notification_type=notification_type)
        is_read = self.request.query_params.get('is_read')
        if is_read is not None:
            if is_read.lower() not in ('true', 'false', '1', '0'):
                raise serializers.ValidationError({'is_read': 'Use true or false.'})
            queryset = queryset.filter(is_read=is_read.lower() in ('true', '1'))
        return queryset.order_by('-created_at')

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        data = self.get_serializer(page, many=True).data
        return Response({
            'success': True,
            'message': 'Notifications retrieved.',
            'data': data,
            'pagination': {
                'count': self.paginator.page.paginator.count,
                'page': self.paginator.page.number,
                'pages': self.paginator.page.paginator.num_pages,
                'next': self.paginator.get_next_link(),
                'previous': self.paginator.get_previous_link(),
            },
        })


class NotificationDetailView(generics.RetrieveAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)


class NotificationReadView(generics.GenericAPIView):
    serializer_class = NotificationResponseSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(description='Mark an owned notification as read.', responses=NotificationResponseSerializer)
    def patch(self, request, pk):
        notification = Notification.objects.filter(pk=pk, recipient=request.user).first()
        if notification is None:
            raise Http404
        mark_notification_as_read(notification)
        return Response({
            'success': True,
            'message': 'Notification marked as read.',
            'data': NotificationSerializer(notification).data,
        })


class NotificationReadAllView(generics.GenericAPIView):
    serializer_class = ReadAllResponseSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description='Mark all of the authenticated user’s notifications as read.',
        responses=ReadAllResponseSerializer,
    )
    def post(self, request):
        now = timezone.now()
        updated = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(is_read=True, read_at=now, updated_at=now)
        return Response({
            'success': True,
            'message': 'Notifications marked as read.',
            'data': {'updated_count': updated},
        })


class NotificationArchiveView(generics.GenericAPIView):
    serializer_class = NotificationResponseSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(description='Archive an owned notification without deleting it.', responses=NotificationResponseSerializer)
    def patch(self, request, pk):
        notification = Notification.objects.filter(pk=pk, recipient=request.user).first()
        if notification is None:
            raise Http404
        notification.is_archived = True
        notification.save(update_fields=['is_archived', 'updated_at'])
        return Response({
            'success': True,
            'message': 'Notification archived.',
            'data': NotificationSerializer(notification).data,
        })


class UnreadNotificationCountView(generics.GenericAPIView):
    serializer_class = UnreadCountResponseSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description='Return the unread, unarchived notification count for the authenticated user.',
        responses=UnreadCountResponseSerializer,
    )
    def get(self, request):
        count = Notification.objects.filter(
            recipient=request.user, is_read=False, is_archived=False
        ).count()
        return Response({
            'success': True,
            'message': 'Unread count retrieved.',
            'data': {'unread_count': count},
        })


class NotificationPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, user):
        preference, _ = NotificationPreference.objects.get_or_create(user=user)
        return preference

    @extend_schema(description='Read the authenticated user’s notification preferences.', responses=NotificationPreferenceSerializer)
    def get(self, request):
        return Response({
            'success': True,
            'message': 'Notification preferences retrieved.',
            'data': NotificationPreferenceSerializer(self.get_object(request.user)).data,
        })

    @extend_schema(
        description='Update only the authenticated user’s notification preferences.',
        request=NotificationPreferenceSerializer,
        responses=NotificationPreferenceSerializer,
    )
    def patch(self, request):
        preference = self.get_object(request.user)
        serializer = NotificationPreferenceSerializer(preference, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            'success': True,
            'message': 'Notification preferences updated.',
            'data': serializer.data,
        })


class DeviceRegistrationThrottle(UserRateThrottle):
    rate = '30/hour'


class DeviceTokenListCreateView(generics.ListCreateAPIView):
    serializer_class = DeviceTokenSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [DeviceRegistrationThrottle]

    def get_queryset(self):
        return DeviceToken.objects.filter(user=self.request.user).order_by('-updated_at')

    def get_serializer_class(self):
        request = getattr(self, 'request', None)
        if request and request.method == 'POST':
            return DeviceTokenInputSerializer
        return DeviceTokenSerializer

    def list(self, request, *args, **kwargs):
        data = DeviceTokenSerializer(self.get_queryset(), many=True).data
        return Response({'success': True, 'message': 'Devices retrieved.', 'data': data})

    def create(self, request, *args, **kwargs):
        serializer = DeviceTokenInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data['device_token']
        with transaction.atomic():
            device = DeviceToken.objects.select_for_update().filter(device_token=token).first()
            if device and device.user_id != request.user.pk:
                return Response({
                    'success': False,
                    'message': 'This device token is already registered to another account.',
                }, status=status.HTTP_409_CONFLICT)
            if device:
                device.platform = serializer.validated_data['platform']
                device.device_name = serializer.validated_data.get('device_name', '')
                device.is_active = True
                device.save(update_fields=['platform', 'device_name', 'is_active', 'updated_at'])
            else:
                try:
                    with transaction.atomic():
                        device = DeviceToken.objects.create(user=request.user, **serializer.validated_data)
                except IntegrityError:
                    return Response({
                        'success': False,
                        'message': 'This device token is already registered.',
                    }, status=status.HTTP_409_CONFLICT)
        return Response({
            'success': True,
            'message': 'Device registered.',
            'data': DeviceTokenSerializer(device).data,
        }, status=status.HTTP_201_CREATED)


class DeviceTokenDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        description='Update an owned device registration. Device tokens are write-only.',
        request=DeviceTokenInputSerializer,
        responses=DeviceTokenSerializer,
    )
    def patch(self, request, pk):
        device = DeviceToken.objects.filter(pk=pk, user=request.user).first()
        if device is None:
            raise Http404
        serializer = DeviceTokenInputSerializer(device, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data.get('device_token')
        if token and DeviceToken.objects.filter(device_token=token).exclude(pk=device.pk).exists():
            return Response({
                'success': False,
                'message': 'This device token is already registered.',
            }, status=status.HTTP_409_CONFLICT)
        serializer.save(is_active=True)
        return Response({
            'success': True,
            'message': 'Device registration updated.',
            'data': DeviceTokenSerializer(device).data,
        })

    @extend_schema(description='Remove an owned device registration.', responses={204: None})
    def delete(self, request, pk):
        device = DeviceToken.objects.filter(pk=pk, user=request.user).first()
        if device is None:
            raise Http404
        device.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DeviceTokenDeactivateView(generics.GenericAPIView):
    serializer_class = DeviceTokenResponseSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(description='Deactivate an owned device registration.', responses=DeviceTokenSerializer)
    def post(self, request, pk):
        device = DeviceToken.objects.filter(pk=pk, user=request.user).first()
        if device is None:
            raise Http404
        device.is_active = False
        device.save(update_fields=['is_active', 'updated_at'])
        return Response({
            'success': True,
            'message': 'Device deactivated.',
            'data': DeviceTokenSerializer(device).data,
        })


class AdminAnnouncementView(APIView):
    permission_classes = [IsAuthorizedNotificationAdmin]

    @extend_schema(
        description='Send an announcement to selected users or an authorized audience. System-wide announcements require a superuser.',
        request=AnnouncementSerializer,
        responses=inline_serializer(
            name='AnnouncementResponse',
            fields={
                'success': serializers.BooleanField(),
                'message': serializers.CharField(),
                'data': inline_serializer(
                    name='AnnouncementResponseData',
                    fields={'recipient_count': serializers.IntegerField()},
                ),
            },
        ),
    )
    def post(self, request):
        serializer = AnnouncementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        recipients = User.objects.all()
        if values.get('recipient_ids'):
            recipients = recipients.filter(pk__in=set(values['recipient_ids']))
        else:
            audience = values['audience']
            if audience == 'PASSENGERS':
                recipients = recipients.filter(role='PASSENGER')
            elif audience == 'RIDERS':
                recipients = recipients.filter(role='RIDER')
            elif audience == 'ALL' and not request.user.is_superuser:
                return Response({
                    'success': False,
                    'message': 'Only a superuser may send system-wide announcements.',
                }, status=403)
        recipient_ids = set(recipients.values_list('pk', flat=True))
        if values.get('recipient_ids') and recipient_ids != set(values['recipient_ids']):
            return Response({'success': False, 'message': 'One or more recipients were not found.'}, status=400)
        created_count = 0
        for recipient in recipients.iterator():
            notification = create_notification(
                recipient=recipient,
                title=values['title'],
                message=values['message'],
                notification_type=values['notification_type'],
                priority=values['priority'],
                data=values.get('data', {}),
            )
            created_count += int(notification is not None)
        return Response({
            'success': True,
            'message': 'Announcement sent.',
            'data': {'recipient_count': created_count},
        }, status=201)


class AdminNotificationStatisticsView(generics.GenericAPIView):
    serializer_class = NotificationStatisticsResponseSerializer
    permission_classes = [IsAuthorizedNotificationAdmin]

    @extend_schema(
        description='Return notification categories, delivery outcomes and recent activity.',
        responses=NotificationStatisticsResponseSerializer,
    )
    def get(self, request):
        recent = Notification.objects.order_by('-created_at')[:20]
        deliveries = NotificationDelivery.objects.values('channel', 'status').annotate(count=Count('id'))
        categories = Notification.objects.values('notification_type').annotate(
            count=Count('id')
        ).order_by('-count')
        return Response({
            'success': True,
            'message': 'Notification statistics retrieved.',
            'data': {
                'total_notifications': Notification.objects.count(),
                'deliveries': list(deliveries),
                'categories': list(categories),
                'recent': [{
                    'id': notification.pk,
                    'recipient_id': notification.recipient_id,
                    'title': notification.title,
                    'notification_type': notification.notification_type,
                    'priority': notification.priority,
                    'created_at': notification.created_at,
                } for notification in recent],
            },
        })
