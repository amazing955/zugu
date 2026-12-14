from django.contrib import admin
from .models import (
    RiderProfile,
    Motorcycle,
    RiderDocument,
    Verification,
    EmergencyContact,
    RiderAccountAction,
)


@admin.register(RiderProfile)
class RiderProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'national_id', 'district', 'status', 'account_status', 'zugu_id')
    list_filter = ('status', 'account_status', 'district')
    search_fields = ('user__username', 'user__phone_number', 'national_id')


@admin.register(Motorcycle)
class MotorcycleAdmin(admin.ModelAdmin):
    list_display = (
        'registration_number',
        'rider',
        'make',
        'ownership_type',
        'is_verified'
    )
    list_filter = ('ownership_type', 'is_verified')
    search_fields = ('registration_number', 'rider__user__username')


@admin.register(RiderDocument)
class RiderDocumentAdmin(admin.ModelAdmin):
    list_display = ('rider', 'document_type', 'status', 'reviewed_by', 'reviewed_at', 'uploaded_at')
    list_filter = ('document_type', 'status')


@admin.register(Verification)
class VerificationAdmin(admin.ModelAdmin):
    list_display = ('rider', 'decision', 'verified_by', 'verified_at')
    list_filter = ('decision',)


@admin.register(EmergencyContact)
class EmergencyContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'rider', 'relationship', 'phone_number', 'is_primary')
    list_filter = ('is_primary',)
    search_fields = ('name', 'phone_number', 'rider__user__username')


@admin.register(RiderAccountAction)
class RiderAccountActionAdmin(admin.ModelAdmin):
    list_display = ('rider', 'action', 'performed_by', 'created_at')
    list_filter = ('action',)