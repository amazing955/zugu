# Emergency / SOS

The emergency application adds SOS reporting without replacing Trips, Incidents,
the existing JWT authentication, or the notifications service. A rider or
passenger can trigger an alert whether or not a trip is registered. If current
coordinates are omitted, the app copies the latest available location from an
active trip into the emergency location history.

## REST API

All paths are rooted at `/api/emergency/` and require JWT authentication unless
otherwise stated. User alert access is limited to the reporter, administrators,
and participants in the alert's associated trip. Trip participants receive a
limited response without reporter descriptions or contact details.

- `POST /trigger/` — trigger an SOS. `trip_id` is optional; coordinates are
  optional and must be supplied as a pair. An optional `Idempotency-Key` header
  makes client retries safe. Set `cannot_safely_provide_details` to `true` to
  send a minimal SOS; the category is normalized to `OTHER`.
- `GET /my-alerts/` — paginated alerts reported by the authenticated user.
- `GET /<id>/` — authorized alert detail.
- `POST /<id>/cancel/` — reporter cancellation while the alert is `ACTIVE`.
- `POST /<id>/location/` — reporter-only GPS update while the alert is open.
- `GET /<id>/locations/` and `/activity/` — authorized location history and
  audit activity (paginated).
- `GET /admin/alerts/` — paginated administrator list with status, priority,
  category, date, assigned-admin, rider, passenger, and reference filters.
- `GET /admin/active/` and `/admin/statistics/` — active queue and status totals.
- `GET /admin/alerts/<id>/` — administrator details.
- `POST /admin/alerts/<id>/acknowledge/`, `/respond/`, `/resolve/`,
  `/false-alarm/`, and `/assign/` — audited lifecycle and assignment actions.
  Resolution notes and false-alarm reasons are mandatory.

Lifecycle changes are enforced by the service layer. Reporter cancellation is
limited to `ACTIVE`; administrators can cancel `ACKNOWLEDGED` alerts. Only
administrators can acknowledge, respond, resolve, assign, or mark false alarms.
`RESPONDING` alerts cannot be resolved by reporters.

## WebSocket

`ws/emergency/<emergency_id>/tracking/` uses the project's JWT Channels
middleware. Connect with a bearer JWT in the WebSocket `Authorization` header
or the existing middleware's `?token=<access-token>` option. Query-string
tokens can appear in infrastructure logs; prefer a protected authorization
header when the client supports it.

The reporter may send:

```json
{
  "type": "location_update",
  "latitude": 0.3136,
  "longitude": 32.5811,
  "accuracy": 8.5,
  "recorded_at": "2026-11-24T00:00:00Z"
}
```

Authorized trip participants and administrators receive `emergency_location`
events. The reporter can also submit locations over REST. Both paths persist
updates, enforce timestamp/coordinate validation and a minimum three-second
interval, and broadcast through a private per-alert Channels group. Closed
alerts reject live subscriptions and updates. Production broadcasting requires
the configured Redis Channels layer; development uses the existing in-memory
layer.

## Notifications and contacts

After the emergency transaction commits, the existing notification service is
asked to notify active administrators and the other trip participant (if any).
Notification payloads include the emergency reference, category, latest
coordinates/timestamp, and an API link, but no national ID, credentials, or
contact phone number. Scheduling is best-effort and does not roll back an alert.
The alert and its audit/contact-attempt records are committed before delivery is
attempted. Redis or Celery unavailability does not roll back an emergency;
in-app alerts remain stored, and WebSocket/push delivery failures are tracked by
the Notifications application for administrative follow-up.

Existing Rider and Passenger emergency contacts are deduplicated and snapshotted
as notification attempts. No SMS gateway is bundled. Without a configured
provider the contact attempt is recorded as `FAILED`; the API does not claim
that a contact was reached. An adapter implementing
`emergency.services.sms.SMSProvider` may be configured with the
`EMERGENCY_SMS_PROVIDER` dotted class setting/environment variable. The adapter
must return `{'success': True, 'provider_reference': '...'}` only after its
provider confirms delivery.

Emergency alerts, activities, contact-attempt records, and trip locations are
retained as safety records. Emergency location histories and the alert's latest
coordinate can be purged after an alert is closed by scheduling
`manage.py purge_expired_locations`; the default retention is 365 days and can
be changed with `EMERGENCY_LOCATION_RETENTION_DAYS`. This command never deletes
the alert or its audit record. Configure the schedule and period to meet the
deployment's legal and safety requirements.
