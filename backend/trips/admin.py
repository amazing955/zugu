from django.contrib import admin

from .models import Trip, TripLocation, TripStatusHistory, FareCorrection, TripPayment, TripRating, PromoCode, TripDecline


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ('trip_id', 'passenger', 'rider', 'motorcycle', 'status', 'estimated_fare', 'requested_at')
    list_filter = ('status', 'currency', 'requested_at')
    search_fields = ('trip_id', 'passenger__passenger_id', 'rider__user__username', 'motorcycle__registration_number')
    readonly_fields = ('trip_id', 'pin_hash', 'requested_at', 'created_at', 'updated_at')


@admin.register(TripLocation)
class TripLocationAdmin(admin.ModelAdmin):
    list_display = ('trip', 'latitude', 'longitude', 'accuracy', 'speed', 'recorded_at')
    list_filter = ('recorded_at',)
    search_fields = ('trip__trip_id',)


@admin.register(TripStatusHistory)
class TripStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ('trip', 'previous_status', 'new_status', 'changed_by', 'timestamp')
    list_filter = ('new_status',)
    search_fields = ('trip__trip_id', 'changed_by__username')


@admin.register(FareCorrection)
class FareCorrectionAdmin(admin.ModelAdmin):
    list_display = ('trip', 'previous_fare', 'corrected_fare', 'corrected_by', 'corrected_at')
    search_fields = ('trip__trip_id', 'corrected_by__username')


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_percent', 'discount_amount', 'usage_count', 'usage_limit', 'is_active', 'expires_at')
    list_filter = ('is_active', 'starts_at', 'expires_at')
    search_fields = ('code', 'description')


@admin.register(TripPayment)
class TripPaymentAdmin(admin.ModelAdmin):
    list_display = ('trip', 'method', 'amount', 'currency', 'status', 'paid_at')
    list_filter = ('method', 'status', 'currency')
    search_fields = ('trip__trip_id', 'provider_reference')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(TripRating)
class TripRatingAdmin(admin.ModelAdmin):
    list_display = ('trip', 'passenger', 'rider', 'score', 'created_at')
    list_filter = ('score', 'created_at')
    search_fields = ('trip__trip_id', 'passenger__user__username', 'rider__user__username')
    readonly_fields = ('created_at',)


@admin.register(TripDecline)
class TripDeclineAdmin(admin.ModelAdmin):
    list_display = ('trip', 'rider', 'reason', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('trip__trip_id', 'rider__user__username')
    readonly_fields = ('created_at',)
