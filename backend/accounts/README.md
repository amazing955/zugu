# Account phone verification

New passenger and rider registrations require a verified Ugandan phone number.
The existing password/JWT login flow is unchanged. Request a six-digit code at
`POST /api/accounts/phone-verification/request/`, then include
`verification_code` in the existing `POST /api/accounts/register/` request.

Codes are stored as keyed hashes, expire after five minutes, and are limited to
five sends per hour with a 60-second resend cooldown and five verification
attempts. A successful registration records `phone_number_verified_at`
separately from `is_verified`, which remains available for existing rider
approval behavior.

## EgoSMS setup

Configure these values in the backend environment (or the ignored local
`backend/.env` file):

```env
EGOSMS_API_USERNAME=your-api-username
EGOSMS_API_PASSWORD=your-api-password
EGOSMS_API_URL=https://comms.egosms.co/api/v1/json/
EGOSMS_SENDER_ID=
```

Get the API username and password from your EgoSMS Comms account under
Settings > API Settings. The sender ID is optional; when blank, the integration
uses EgoSMS as the sender. If you configure a sender ID, it must be approved
for your account and no longer than 11 characters.

The backend sends a JSON POST request to the official EgoSMS Comms endpoint.
Ugandan phone numbers are sent in international format without the leading
plus sign (for example, `2567XXXXXXXX`). EgoSMS returns HTTP 200 for both
successful and failed submissions, so the integration checks the JSON
`Status` field and only treats `Status: OK` as accepted. The returned
`MsgFollowUpUniqueCode` is stored as the provider reference.

After adding the credentials, restart the Django backend and request a
verification code using a Ugandan number in E.164 format (`+256...`). A
successful API submission means the provider accepted the message; it is not
proof that the handset received it. Check the EgoSMS transaction/delivery
reports when investigating delivery.

Never commit credentials or print them in logs. Keep the real values in your
deployment secret manager or ignored local environment file.
