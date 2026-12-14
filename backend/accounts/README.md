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

## Africa's Talking sandbox setup

Configure these values in the backend process environment:

```env
AFRICASTALKING_USERNAME=sandbox
AFRICASTALKING_API_KEY=<sandbox-api-key-from-your-secret-manager>
AFRICASTALKING_SMS_URL=https://api.sandbox.africastalking.com/version1/messaging
AFRICASTALKING_SENDER_ID=
```

Never commit or log the API key. The sandbox only delivers to destinations
allowed by the Africa's Talking sandbox account; configure/verify the test
recipient there. Start the Django API with those environment variables, then
submit a registration in the frontend or call the request-code endpoint with a
Ugandan number in E.164 format (`+256...`). The endpoint sends a six-digit
verification code; complete registration with that code.

The backend uses Africa's Talking's form-encoded SMS API directly and requires
no additional SDK. SMS API acceptance is recorded as provider acceptance, not
proof that the handset received the message. Move to production only after
adding approved production credentials and sender ID through the deployment
secret manager and explicitly setting the production endpoint.
