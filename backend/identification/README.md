# Identification

This app gives each existing rider/passenger profile a ZUGU identification
number and a rotatable QR reference. It does not duplicate user, rider,
passenger, motorcycle, verification, or trip records.

## Configuration

Set `ZUGU_PUBLIC_BASE_URL` to the canonical HTTPS origin used in QR verification
URLs. QR images are generated on demand; no public QR image file is stored.
QR references are generated from 32 cryptographically random bytes and old
references remain revoked in the database for audit and rejection.

## APIs

Endpoints are rooted at `/api/identification/` and use the project's JWT
authentication unless stated otherwise.

- `GET /me/` — authenticated user's identification profile and QR verification URL.
- `GET /me/qr/` — private, no-store PNG QR image.
- `POST /me/qr/regenerate/` and `/me/qr/revoke/` — rotate or revoke the owner's
  reference.
- `POST /verify/` — authenticated QR verification.
- `GET /public/verify/<secure_reference>/` — rate-limited public verification
  containing only approved identity and verified primary motorcycle fields.
- `GET /my-history/` — scans initiated by the authenticated user.
- `POST /trips/<trip_id>/verify-rider/` and `/verify-passenger/` — participant-only
  identity checks for accepted/arrived trips. These checks do not start trips or
  alter trip PIN state.
- `GET /trips/<trip_id>/verification-status/` and `/identity-history/` — trip
  participant views of confirmation state and relevant audit history.
- Staff-only endpoints under `/admin/` list profiles, logs, aggregate statistics,
  revoke QR references, reactivate identification profiles, and suspend
  compromised profiles.

Public responses always use current account/profile verification state. Rider
verification requires the existing latest `APPROVED` verification record;
passenger verification requires existing `VERIFIED` history. A QR code alone
never represents verified status. No national IDs, phone numbers, addresses,
verification notes, or private images are returned.
