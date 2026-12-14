# ZUGU Mobile

Independent Expo Router application for the existing ZUGU Django backend. The
React web app and backend are separate and are not modified by this app.

## Local setup

```bash
cd mobile
npm install
cp .env.example .env.local
```

Set `EXPO_PUBLIC_API_BASE_URL` in `.env.local` to an address reachable from the
device. The default example is for the Android emulator (`10.0.2.2`). Use
`127.0.0.1` for the iOS simulator or the development computer's LAN IP for a
physical phone. Use HTTPS for deployed environments.

`EXPO_PUBLIC_GOOGLE_MAPS_API_KEY` is optional for building, but map tiles need
an API key restricted to the app's Android package/signing certificate and iOS
bundle identifier. Expo public variables are bundled into the app; never put
server credentials or private keys in them.

Start Expo:

```bash
npm start
npm run android
npm run ios
```

iOS device builds require macOS/Xcode or an EAS build. Install development
builds for testing native maps, camera, notifications, and location permissions.

## Current foundation

- Expo SDK 58, TypeScript, Expo Router, and NativeWind.
- Manrope font files, ZUGU palette, reusable controls, badges, cards, and tabs.
- Passenger/rider role selection, account registration and login against the
  existing Django account endpoints.
- Access and refresh tokens stored using Expo SecureStore; one-time access
  token refresh on API 401 responses.
- Browser previews use in-memory tokens because Expo SecureStore is a native
  capability; reloading the web preview clears its session.
- Passenger and rider dashboards with a native map preview.
- TanStack Query provider and authenticated profile query.
- Passenger pickup uses foreground location only after the user requests it;
  Android and iOS support map-pin selection, while browser previews accept
  manually entered coordinates.
- Camera and notifications packages are available for later work; their
  permissions are not requested until a feature needs them.

## Existing API mapping and unfinished work

The backend is authoritative for roles, verification, trip state, fare, emergency
delivery, and notification state. The API contract audit was performed against
the Django URL configurations, serializers, views, permissions, and consumers.

### Accounts

Routes are under `/api/accounts/` and use JWT Bearer authentication except
phone-verification request, registration, and login.

- `POST login/`: `{username, password}`; returns `{access, refresh, user}`.
  `user` contains `id, username, email, phone_number, role, is_verified`.
- `POST phone-verification/request/`: `{phone_number}`; sends a six-digit
  verification code and returns `{success, message}`.
- `POST register/`: `{username, email, phone_number, verification_code,
  password, password2, role}`. Roles are `PASSENGER` or `RIDER`.
- `GET me/`: returns `{success, message, user}`. The user includes
  `id, username, email, phone_number, role, profile_photo, is_verified,
  created_at`.
- `PATCH` or `PUT profile/update/`: supports `email, phone_number,
  profile_photo`; responds with the updated `user`. The mobile UI currently
  offers email updates only because changing a phone number invalidates its
  verified timestamp and there is no phone-change verification endpoint.
- `POST change-password/`: `{current_password, new_password,
  confirm_password}`; backend password policy applies and asks the user to
  log in again.
- `POST token/refresh/`: `{refresh}`; currently returns a new `access` token.
- `POST logout/`: `{refresh}`; blacklists the refresh token.

`ADMIN` is a valid backend role but has no mobile interface. The mobile app
rejects it instead of routing an administrator into passenger or rider screens.
There is no password-reset endpoint in the audited account routes.

### Passenger and rider profiles

Routes are under `/api/passengers/` and `/api/riders/`, respectively. These
endpoints require JWT authentication and enforce the corresponding account
role.

- Passenger `POST profile/create/` accepts `date_of_birth, gender, address,
  district, sub_county, bio`; `district` is required. `GET me/` returns the
  profile serializer directly. `PATCH me/update/` accepts those same profile
  fields. `GET profile/completion/`, `GET verification/status/`,
  `GET account/status/`, and `GET dashboard/` return `{success, message,
  data}` envelopes (dashboard has passenger, profile completion, contacts,
  stats, and recent activity fields).
- Passenger emergency contacts use `GET/POST emergency-contacts/`,
  `GET/PATCH/DELETE emergency-contacts/<id>/`, and
  `POST emergency-contacts/<id>/set-primary/`. Contact input fields are
  `full_name, relationship, phone_number, email, is_primary`.
- Passenger documents use `GET/POST verification/documents/`,
  `GET/DELETE verification/documents/<id>/`, and protected
  `GET verification/documents/<id>/file/`. Upload is multipart with
  `document_type, document_file, document_number`; accepted extensions are
  PDF/JPG/JPEG/PNG and the size limit is 5 MiB.
- Rider profile creation is `POST /api/riders/register/` and requires an
  authenticated RIDER with no existing profile. It accepts
  `national_id, date_of_birth, address, district, emergency_contact_name,
  emergency_contact_phone`, and a nested `motorcycle` object
  (`registration_number, make, model, color, year, ownership_type,
  is_primary`). It returns `{success, message, data}`.
- Rider profile uses `GET me/` and `PATCH me/update/`; motorcycle resources
  use `GET/POST motorcycles/`, `GET/PATCH/PUT/DELETE motorcycles/<id>/`,
  and `PATCH motorcycles/<id>/primary/`. Registration number, make, and
  ownership type are required when creating a motorcycle. A primary or
  verified motorcycle cannot be deleted.
- Rider documents use `GET/POST documents/`,
  `GET/PATCH/DELETE documents/<id>/`, and protected
  `GET documents/<id>/file/`. Upload fields are `document_type,
  document_file, document_number`, with PDF/JPG/JPEG/PNG up to 5 MiB.
  A rider cannot have two pending documents of the same type.
- Rider verification uses `POST verification/submit/` and
  `GET verification/status/`; the profile/dashboard expose status, account
  status, motorcycles, documents, and verification progress. Rider QR display
  routes are `GET identification/` and `GET qr-code/`.
- The rider review submission service requires date of birth, address,
  district, a motorcycle, and National ID, driving permit, and motorcycle
  logbook documents. Approval requires those documents to be approved.
- Account `PATCH /api/accounts/profile/update/` accepts `profile_photo` as a
  multipart image. Motorcycle creation also accepts an optional `photo`, but
  the initial nested rider registration serializer and motorcycle update
  serializer do not accept a photo. The mobile app uploads motorcycle photos
  only when adding a motorcycle, not when editing one.

### Trips and identification

- Passenger trip routes are `/api/trips/request/`, `my-trips/`,
  `passenger/history/`, and `passenger/dashboard/`. A trip request accepts
  `pickup_location, pickup_latitude, pickup_longitude, destination_location,
  destination_latitude, destination_longitude, passenger_notes`. Backend
  computes estimated distance/fare; a successful response is
  `{success, message, data: trip}`. The trip includes `trip_id`, participant
  display fields, coordinates, status, fare/distance/duration estimates, and
  timestamps.
- Rider trip routes are `rider/available/`, `rider/my-trips/`,
  `rider/history/`, and `rider/dashboard/`. Lifecycle routes are
  `<trip_id>/accept/` (optional `motorcycle_id`), `arrived/`, `verify-pin/`
  (`pin`), `start/`, `complete/` (optional destination coordinates),
  `cancel/` (`reason`), and `location/` (coordinates, accuracy, speed, and
  optional recorded timestamp). Backend only allows the assigned, eligible
  rider to progress a trip. States are `REQUESTED, ACCEPTED, ARRIVED,
  IN_PROGRESS, COMPLETED, CANCELLED, EXPIRED`.
- Passenger PIN flow: `POST <trip_id>/reveal-pin/` returns
  `{data: {verification_pin, expires_at}}` only during `ACCEPTED` or `ARRIVED`.
  Rider verification is allowed only after `ARRIVED`; trip start requires the
  PIN to have been verified.
- There is no separate fare-quote, address-search/geocoding, trip-rejection,
  or rider online/offline availability endpoint. The mobile app must not
  calculate fares or claim availability has changed independently of the API.
- Trip states are `REQUESTED`, `ACCEPTED`, `ARRIVED`, `IN_PROGRESS`,
  `COMPLETED`, `CANCELLED`, and `EXPIRED`. Only the backend controls the
  transitions. Passenger cancellation requires a reason; the backend permits
  cancellation only for an allowed active state. Rider acceptance uses the
  backend-selected verified primary motorcycle, or its first verified
  motorcycle, unless a `motorcycle_id` is supplied.
- Identification routes are under `/api/identification/`. `GET me/` returns
  the current identification profile and active QR URL; `GET me/qr/` returns a
  private PNG. `POST me/qr/regenerate/` rotates it and `POST me/qr/revoke/`
  accepts optional `{reason}`. Authenticated `POST verify/` accepts
  `{secure_reference}` and returns an outcome plus privacy-limited identity.
  Trip checks use `POST trips/<trip_id>/verify-rider/` or
  `verify-passenger/` with that same payload; status/history routes are
  `GET trips/<trip_id>/verification-status/` and `identity-history/`.

### Emergencies, incidents, and notifications

- Emergency routes use `/api/emergency/`. `POST trigger/` accepts optional
  `trip_id` (public trip identifier), `category, description,
  cannot_safely_provide_details, latitude, longitude, location_accuracy,
  recorded_at`; coordinates must be supplied together. An optional
  `Idempotency-Key` header makes retries safe. The record is saved before
  delivery work and returns `{success, message, data: alert}`.
  `GET my-alerts/`, `GET <id>/`, `POST <id>/cancel/` (optional `{notes}`),
  `POST <id>/location/` (`latitude, longitude, accuracy, recorded_at`),
  `GET <id>/locations/`, and `GET <id>/activity/` are available subject to
  participant authorization. Emergency statuses are `ACTIVE, ACKNOWLEDGED,
  RESPONDING, RESOLVED, FALSE_ALARM, CANCELLED`. Delivery status is tracked
  server-side; mobile must retain/display an alert even if delivery fails.
- Incidents use `/api/incidents/`. `POST /` accepts `reported_rider_id` for a
  passenger or `reported_passenger_id` for a rider, optional integer `trip_id`
  (database trip primary key), `incident_type, category, severity,
  description, incident_at`, optional location description and coordinate
  pair. `GET my-incidents/`, `GET/PATCH <id>/` (editing only while
  `SUBMITTED`), evidence `GET/POST <id>/evidence/`, information request
  `GET <id>/information-requests/` and response
  `POST <id>/information-requests/<request_id>/respond/` are supported.
  Evidence is private; upload is multipart `file` plus optional `description`
  and `information_request_id`, currently validated as a real PDF or JPEG,
  PNG, or WebP image within `INCIDENT_MAX_EVIDENCE_SIZE` (10 MiB default).
- Notifications use `/api/notifications/`: paginated `GET /` with `archived`,
  `type`, and `is_read` filters; `GET <id>/`; `PATCH <id>/read/`;
  `POST read-all/`; `GET unread-count/`; `PATCH <id>/archive/`; and
  `GET/PATCH preferences/`. Device tokens use `GET/POST devices/`,
  `PATCH/DELETE devices/<id>/`, and `POST devices/<id>/deactivate/`.
  Device registration accepts `{device_token, platform, device_name}` where
  platform is `ANDROID`, `IOS`, or `WEB`. Token values are write-only.

### WebSockets

The backend ASGI router exposes:

- `ws/trips/<trip_id>/tracking/`: only the active trip's passenger and
  assigned eligible rider may connect. Rider sends
  `{type: "location_update", latitude, longitude, accuracy, speed,
  timestamp}` (timestamp may also be `recorded_at`); broadcasts are
  `{type: "rider_location", trip_id, latitude, longitude, accuracy, speed,
  recorded_at}`. Rider updates are limited to one every three seconds.
- `ws/emergency/<alert_id>/tracking/`: authorized alert participants may
  receive updates, only the reporter may send
  `{type: "location_update", latitude, longitude, accuracy, recorded_at}`.
  Broadcasts use `type: "emergency_location"`.
- `ws/notifications/`: private to the authenticated user; server messages
  are `{type: "notification", notification}`. Use REST for state changes.

JWT can be sent in a WebSocket Authorization Bearer header or as the `token`
query parameter. Use WSS in production. Query-string tokens can appear in
proxy/access logs, so production infrastructure must redact that parameter.

### Mobile integration status

Account registration/login, secure token persistence, current-user retrieval,
email profile update, and password change are connected. Refresh requests are
single-flight; a temporary refresh/network failure preserves stored credentials,
while definitive expired/invalid refresh responses clear them. The account
screen signs out after a successful password update.

Passenger and rider profile screens use the verified profile, contact,
verification, account-status, motorcycle, and rider-document APIs. Account
profile-photo upload uses the existing profile-update endpoint.

Passenger trip booking uses `POST /api/trips/request/`; current pickup location
requires explicit foreground permission. Android and iOS can select either
location by tapping the map. The browser preview accepts coordinate fields.
Location labels are user-entered; the backend has no geocoding endpoint. The
backend computes and returns the estimated fare with a successful booking.
Active rides and trip history use the passenger list/history APIs. Passenger
PIN reveal and cancellation use the existing endpoints, with the backend
remaining authoritative for validity and status transitions.

Verified, active riders with a verified motorcycle can poll
`GET /api/trips/rider/available/`; accepted trips and history use the rider
list/history APIs. The backend returns unassigned requested trips without a
proximity filter and does not provide online/offline availability. The mobile
workflow supports accept, arrival, PIN verification, start, and completion.
The backend defaults acceptance to the verified primary motorcycle or the
first verified motorcycle.

QR scanning, WebSocket tracking, rider GPS submission, SOS, incidents,
notification inbox, and push-device registration remain unwired. No
unimplemented endpoint is simulated as successful. No separate trip
rejection, fare quote, geocoding, availability, password reset, or
phone-number-change verification API was found in the audited routes.

Native map tiles require the optional restricted Maps API key. The backend
does not provide an address lookup service; trip coordinates and location
labels must be selected or supplied by the passenger.

## Checks

```bash
npm run typecheck
npx expo export --platform web
npx expo export --platform android
```
