from django.contrib import admin

from .models import (
    PassengerProfile,
    PassengerEmergencyContact,
    PassengerVerification,
    PassengerDocument,
    PassengerAccountAction,
)


@admin.register(PassengerProfile)
class PassengerProfileAdmin(admin.ModelAdmin):
    list_display = ('passenger_id', 'user', 'district', 'account_status', 'profile_completed', 'created_at')
    list_filter = ('account_status', 'profile_completed', 'district')
    search_fields = ('passenger_id', 'user__username', 'user__phone_number')
    readonly_fields = ('passenger_id', 'created_at', 'updated_at')


@admin.register(PassengerEmergencyContact)
class PassengerEmergencyContactAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'passenger', 'relationship', 'phone_number', 'is_primary')
    list_filter = ('is_primary',)
    search_fields = ('full_name', 'phone_number', 'passenger__passenger_id')


@admin.register(PassengerVerification)
class PassengerVerificationAdmin(admin.ModelAdmin):
    list_display = ('passenger', 'status', 'reviewed_by', 'reviewed_at', 'submitted_at')
    list_filter = ('status',)
    search_fields = ('passenger__passenger_id', 'passenger__user__username')
    readonly_fields = ('submitted_at', 'updated_at')


@admin.register(PassengerDocument)
class PassengerDocumentAdmin(admin.ModelAdmin):
    list_display = ('passenger', 'document_type', 'status', 'reviewed_by', 'reviewed_at')
    list_filter = ('document_type', 'status')
    search_fields = ('passenger__passenger_id', 'document_number')
    readonly_fields = ('uploaded_at',)


@admin.register(PassengerAccountAction)
class PassengerAccountActionAdmin(admin.ModelAdmin):
    list_display = ('passenger', 'action', 'performed_by', 'created_at')
    list_filter = ('action',)
    search_fields = ('passenger__passenger_id', 'performed_by__username')
    readonly_fields = ('created_at',)
