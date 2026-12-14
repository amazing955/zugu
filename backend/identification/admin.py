from django.contrib import admin

from .models import IdentificationLog, IdentificationProfile, QRReference, TripIdentityVerification


class ReadOnlyAuditAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)


@admin.register(IdentificationProfile)
class IdentificationProfileAdmin(ReadOnlyAuditAdmin):
    list_display = (
        'identification_number', 'identification_type', 'user',
        'is_active', 'created_at',
    )
    list_filter = ('identification_type', 'is_active', 'created_at')
    search_fields = ('identification_number', 'user__username')
    ordering = ('-created_at',)


@admin.register(QRReference)
class QRReferenceAdmin(ReadOnlyAuditAdmin):
    list_display = (
        'id', 'identification', 'is_active', 'created_at',
        'revoked_at', 'revoked_by',
    )
    list_filter = ('is_active', 'created_at', 'revoked_at')
    search_fields = ('identification__identification_number',)
    exclude = ('reference',)


@admin.register(IdentificationLog)
class IdentificationLogAdmin(ReadOnlyAuditAdmin):
    list_display = (
        'initiated_by', 'identification_type', 'outcome',
        'verification_method', 'associated_trip', 'timestamp',
    )
    list_filter = ('identification_type', 'outcome', 'verification_method', 'timestamp')
    search_fields = (
        'initiated_by__username', 'scanned_identification__identification_number',
        'associated_trip__trip_id',
    )


@admin.register(TripIdentityVerification)
class TripIdentityVerificationAdmin(ReadOnlyAuditAdmin):
    list_display = (
        'trip', 'verified_user', 'expected_participant',
        'verification_result', 'identity_matches', 'timestamp',
    )
    list_filter = ('verification_result', 'identity_matches', 'timestamp')
    search_fields = ('trip__trip_id', 'verified_user__username', 'expected_participant__username')
