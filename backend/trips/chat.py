from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Trip, TripMessage


CHAT_ACTIVE_STATUSES = {'ACCEPTED', 'ARRIVED', 'IN_PROGRESS'}


class TripMessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.IntegerField(read_only=True)
    sender_name = serializers.SerializerMethodField()
    sender_role = serializers.CharField(source='sender.role', read_only=True)

    class Meta:
        model = TripMessage
        fields = ('id', 'body', 'sender_id', 'sender_name', 'sender_role', 'created_at', 'read_at')
        read_only_fields = fields

    def get_sender_name(self, obj):
        return obj.sender.get_full_name() or obj.sender.username


class TripMessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=1000, trim_whitespace=True)


class TripChatView(APIView):
    permission_classes = [IsAuthenticated]

    def _trip_and_access(self, request, trip_id):
        trip = Trip.objects.select_related('passenger__user', 'rider__user').filter(trip_id=trip_id).first()
        if trip is None:
            return None, False
        is_passenger = request.user.role == 'PASSENGER' and trip.passenger.user_id == request.user.id
        is_rider = request.user.role == 'RIDER' and trip.rider_id and trip.rider.user_id == request.user.id
        return trip, bool(is_passenger or is_rider)

    def get(self, request, trip_id):
        trip, allowed = self._trip_and_access(request, trip_id)
        if trip is None:
            return Response({'detail': 'Trip not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not allowed:
            return Response({'detail': 'You are not a participant in this trip.'}, status=status.HTTP_403_FORBIDDEN)

        trip.messages.filter(read_at__isnull=True).exclude(sender=request.user).update(read_at=timezone.now())
        messages = trip.messages.select_related('sender').all()[:300]
        return Response({
            'messages': TripMessageSerializer(messages, many=True).data,
            'can_send': trip.status in CHAT_ACTIVE_STATUSES,
        })

    def post(self, request, trip_id):
        trip, allowed = self._trip_and_access(request, trip_id)
        if trip is None:
            return Response({'detail': 'Trip not found.'}, status=status.HTTP_404_NOT_FOUND)
        if not allowed:
            return Response({'detail': 'You are not a participant in this trip.'}, status=status.HTTP_403_FORBIDDEN)
        if trip.status not in CHAT_ACTIVE_STATUSES:
            return Response({'detail': 'Chat is available after a rider accepts and closes when the trip ends.'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = TripMessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        body = serializer.validated_data['body']
        if not body:
            return Response({'detail': 'Message cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)

        message = TripMessage.objects.create(trip=trip, sender=request.user, body=body)
        recipient = (
            trip.rider.user if request.user.role == 'PASSENGER' and trip.rider_id
            else trip.passenger.user if request.user.role == 'RIDER'
            else None
        )
        try:
            if recipient:
                from notifications.services.notification_service import schedule_notification
                schedule_notification(
                    recipient,
                    title='New trip message',
                    message=f'{request.user.get_full_name() or request.user.username}: {body[:120]}',
                    notification_type='TRIP_MESSAGE',
                    related_trip=trip,
                    data={'trip_id': trip.trip_id, 'message_id': message.pk},
                )
        except Exception:
            # Messaging should still succeed if push/in-app notification delivery is unavailable.
            pass
        return Response(TripMessageSerializer(message).data, status=status.HTTP_201_CREATED)
