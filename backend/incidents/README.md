# Incidents

Authenticated riders and passengers can report incidents involving the opposite
party. Reporter identity and role are derived from the authenticated account.
When a trip is supplied, the reporter and reported party must be its actual
participants. Reported parties do not receive access to reports, private
evidence, investigation history, or internal activities.

## API

All endpoints are under `/api/incidents/` and use the project's JWT
authentication.

- `POST /` — submit an incident.
- `GET /my-incidents/` — list the authenticated user's own reports.
- `GET|PATCH /<incident_id>/` — read an owned report; edit only while submitted.
- `GET|POST /<incident_id>/evidence/` — list authorized evidence metadata or upload
  evidence.
- `GET /evidence/<evidence_id>/download/` — authorized private download.
- `GET /<incident_id>/information-requests/` and
  `POST /<incident_id>/information-requests/<request_id>/respond/` — information
  request workflow.
- `GET /<incident_id>/history/` and `/activities/` — participant-safe audit views.
- Staff-only investigation endpoints under `/admin/` support filtering, status
  transitions, assignment, resolution, rejection, closure and aggregate
  statistics. `POST /evidence/<evidence_id>/review/` reviews evidence.

Evidence is restricted to JPEG, PNG, WebP and PDF. Its actual content is checked,
and upload size is limited by `INCIDENT_MAX_EVIDENCE_SIZE` (10 MiB by default).
Files are stored outside `MEDIA_ROOT` under `INCIDENT_PRIVATE_MEDIA_ROOT` and are
never exposed with a public media URL. Deployments should mount this directory
on private durable storage and back it up according to evidence-retention policy.

Incident notifications use the existing Notifications service and are scheduled
after commit. Only the reporter, assigned administrator, and staff moderators
receive appropriate progress alerts; reported parties are not automatically
notified.
