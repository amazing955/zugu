from django.contrib import admin
from django.contrib import messages
from django.core.exceptions import ValidationError

from .models import (
    Incident,
    IncidentActivity,
    IncidentEvidence,
    IncidentInformationRequest,
    IncidentStatusHistory,
)
from .services import review_evidence


class ReadOnlyIncidentModelAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)


@admin.register(Incident)
class IncidentAdmin(ReadOnlyIncidentModelAdmin):
    list_display = (
        'incident_reference', 'reporter_role', 'incident_type',
        'severity', 'status', 'assigned_admin', 'created_at',
    )
    list_filter = ('reporter_role', 'incident_type', 'severity', 'status', 'created_at')
    search_fields = (
        'incident_reference', 'reported_by__username',
        'reported_rider__user__username', 'reported_passenger__user__username',
    )
    ordering = ('-created_at',)


@admin.register(IncidentEvidence)
class IncidentEvidenceAdmin(ReadOnlyIncidentModelAdmin):
    actions = ('approve_pending_evidence', 'reject_pending_evidence')
    list_display = (
        'id', 'incident', 'uploaded_by', 'evidence_type',
        'verification_status', 'uploaded_at', 'reviewed_by',
    )
    list_filter = ('evidence_type', 'verification_status', 'uploaded_at')
    search_fields = ('incident__incident_reference', 'uploaded_by__username')
    exclude = ('file',)

    @admin.action(description='Approve selected pending evidence')
    def approve_pending_evidence(self, request, queryset):
        self._review_selected_evidence(request, queryset, 'APPROVED')

    @admin.action(description='Reject selected pending evidence')
    def reject_pending_evidence(self, request, queryset):
        self._review_selected_evidence(request, queryset, 'REJECTED')

    def _review_selected_evidence(self, request, queryset, decision):
        reviewed = 0
        for evidence in queryset.select_related('incident'):
            try:
                review_evidence(evidence, request.user, decision)
            except ValidationError as exc:
                self.message_user(
                    request,
                    f'Evidence {evidence.pk} could not be reviewed: {exc}',
                    level=messages.ERROR,
                )
            else:
                reviewed += 1
        if reviewed:
            self.message_user(request, f'{reviewed} evidence item(s) reviewed.')


@admin.register(IncidentStatusHistory)
class IncidentStatusHistoryAdmin(ReadOnlyIncidentModelAdmin):
    list_display = ('incident', 'previous_status', 'new_status', 'changed_by', 'timestamp')
    list_filter = ('new_status', 'timestamp')
    search_fields = ('incident__incident_reference', 'changed_by__username')


@admin.register(IncidentActivity)
class IncidentActivityAdmin(ReadOnlyIncidentModelAdmin):
    list_display = ('incident', 'activity_type', 'actor', 'is_internal', 'created_at')
    list_filter = ('activity_type', 'is_internal', 'created_at')
    search_fields = ('incident__incident_reference', 'actor__username')


@admin.register(IncidentInformationRequest)
class IncidentInformationRequestAdmin(ReadOnlyIncidentModelAdmin):
    list_display = ('incident', 'requested_by', 'requested_at', 'due_at', 'responded_at')
    list_filter = ('requested_at', 'responded_at')
    search_fields = ('incident__incident_reference', 'requested_by__username')
