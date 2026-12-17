from decimal import Decimal
from django.db.models import Avg, Count
from .services.fare_service import haversine_km
from rest_framework import serializers

from .models import Trip, TripLocation, TripStatusHistory


class TripCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Trip
        fields = [
            'pickup_location', 'pickup_latitude', 'pickup_longitude',
            'destination_location', 'destination_latitude', 'destination_longitude',
            'passenger_notes', 'ride_category', 'payment_method',
            'scheduled_for', 'promo_code',
        ]

    def validate_payment_method(self, value):
        if value != 'CASH':
            raise serializers.ValidationError(
                'Mobile money payments are not enabled yet. Choose cash for this ride.'
            )
        return value

    def validate_scheduled_for(self, value):
        from django.utils import timezone
        if value and value <= timezone.now():
            raise serializers.ValidationError('Scheduled pickup must be in the future.')
        if value and value > timezone.now() + __import__('datetime').timedelta(days=30):
            raise serializers.ValidationError('Rides can only be scheduled up to 30 days ahead.')
        return value

    def validate(self, attrs):
        for field in ('pickup_latitude', 'destination_latitude'):
            if attrs[field] < Decimal('-90') or attrs[field] > Decimal('90'):
                raise serializers.ValidationError({field: 'Latitude must be between -90 and 90.'})
        for field in ('pickup_longitude', 'destination_longitude'):
            if attrs[field] < Decimal('-180') or attrs[field] > Decimal('180'):
                raise serializers.ValidationError({field: 'Longitude must be between -180 and 180.'})
        if not attrs['pickup_location'].strip():
            raise serializers.ValidationError({'pickup_location': 'Pickup location is required.'})
        if not attrs['destination_location'].strip():
            raise serializers.ValidationError({'destination_location': 'Destination location is required.'})
        return attrs


class TripSerializer(serializers.ModelSerializer):
    passenger_id = serializers.CharField(source='passenger.passenger_id', read_only=True)
    passenger_name = serializers.SerializerMethodField()
    rider_name = serializers.SerializerMethodField()
    rider_zugu_id = serializers.CharField(source='rider.zugu_id', read_only=True)
    motorcycle_registration = serializers.CharField(source='motorcycle.registration_number', read_only=True)
    motorcycle_make = serializers.CharField(source='motorcycle.make', read_only=True)
    motorcycle_model = serializers.CharField(source='motorcycle.model', read_only=True)
    rider_phone = serializers.CharField(source='rider.user.phone_number', read_only=True)
    passenger_phone = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()
    rating_score = serializers.SerializerMethodField()
    rider_rating_average = serializers.SerializerMethodField()
    rider_rating_count = serializers.SerializerMethodField()
    rider_pickup_distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            'id', 'trip_id', 'passenger_id', 'passenger_name',
            'rider_name', 'rider_zugu_id', 'motorcycle_registration',
            'motorcycle_make', 'motorcycle_model',
            'pickup_location', 'pickup_latitude', 'pickup_longitude',
            'destination_location', 'destination_latitude', 'destination_longitude',
            'status', 'estimated_distance_km', 'actual_distance_km',
            'estimated_duration_minutes', 'actual_duration_minutes',
            'estimated_fare', 'final_fare', 'currency', 'passenger_notes',
            'ride_category', 'payment_method', 'payment_status', 'scheduled_for',
            'promo_code', 'discount_amount', 'rider_phone', 'passenger_phone', 'rating_score',
            'rider_rating_average', 'rider_rating_count', 'rider_pickup_distance_km',
            'requested_at', 'accepted_at', 'arrived_at', 'started_at',
            'completed_at', 'cancelled_at', 'cancellation_reason',
        ]
        read_only_fields = fields

    def get_passenger_name(self, obj):
        user = obj.passenger.user
        return user.get_full_name() or user.username

    def get_rider_name(self, obj):
        if not obj.rider:
            return None
        user = obj.rider.user
        return user.get_full_name() or user.username

    def get_passenger_phone(self, obj):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if (
            user and getattr(user, 'role', None) == 'RIDER'
            and obj.rider_id and obj.rider.user_id == user.pk
        ):
            return obj.passenger.user.phone_number
        return None

    def get_payment_status(self, obj):
        payment = getattr(obj, 'payment', None)
        return payment.status if payment else ('PENDING' if obj.status == 'COMPLETED' else None)

    def get_rating_score(self, obj):
        rating = getattr(obj, 'rating', None)
        return rating.score if rating else None

    def get_rider_rating_average(self, obj):
        if not obj.rider_id:
            return None
        value = obj.rider.received_ratings.aggregate(value=Avg('score'))['value']
        return round(float(value), 1) if value is not None else None

    def get_rider_rating_count(self, obj):
        return obj.rider.received_ratings.count() if obj.rider_id else 0

    def get_rider_pickup_distance_km(self, obj):
        request = self.context.get('request')
        rider = getattr(getattr(request, 'user', None), 'rider_profile', None)
        if not rider or rider.last_latitude is None or rider.last_longitude is None:
            return None
        distance = haversine_km(
            rider.last_latitude, rider.last_longitude,
            obj.pickup_latitude, obj.pickup_longitude,
        )
        return str(distance)


class TripLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripLocation
        fields = ['id', 'source', 'latitude', 'longitude', 'accuracy', 'speed', 'recorded_at', 'created_at']
        read_only_fields = ['id', 'source', 'created_at']

    def validate_latitude(self, value):
        if value < Decimal('-90') or value > Decimal('90'):
            raise serializers.ValidationError("Latitude must be between -90 and 90.")
        return value

    def validate_longitude(self, value):
        if value < Decimal('-180') or value > Decimal('180'):
            raise serializers.ValidationError("Longitude must be between -180 and 180.")
        return value


class TripStatusHistorySerializer(serializers.ModelSerializer):
    changed_by = serializers.CharField(source='changed_by.username', read_only=True)

    class Meta:
        model = TripStatusHistory
        fields = ['id', 'previous_status', 'new_status', 'changed_by', 'reason', 'timestamp']
