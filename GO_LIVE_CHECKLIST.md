# ZUGU Go-live checklist

## Local development

1. Start the Django API from `backend`:
   ```bash
   source .venv/bin/activate
   python manage.py migrate
   python manage.py runserver 0.0.0.0:8000
   ```
2. Start the mobile app from `mobile`:
   ```bash
   npm install
   npx expo start
   ```
3. The current `mobile/.env.local` API URL is configured for the development computer. For a physical phone on the same Wi-Fi, set `EXPO_PUBLIC_API_BASE_URL` to `http://<computer-LAN-IP>:8000/api`, and allow that host through the local firewall and Django host/CORS settings.
4. Rebuild the native app after changing Expo location permissions or adding background location support. Background location requires the rider to grant the system permission.

## Current working ride workflows

- Passenger phone/username login, phone-verified registration, passenger Google sign-in.
- Passenger pickup/destination lookup using Photon, trip requests, scheduled pickup, promo codes, cash payment, cancellation, trip tracking, history and rider rating.
- Rider verification, online/offline status, nearby dispatch, accept/decline, pickup PIN, trip lifecycle, background location task, cash collection confirmation and earnings totals.
- Emergency SOS, REST notifications, in-app notification WebSocket updates and rider/passenger alert feeds.
- OpenStreetMap map tiles and OSRM route geometry.

## External services required before public launch

- **Payments:** cash collection is implemented. MTN MoMo and Airtel Money checkout/confirmation are not enabled; configure merchant accounts, credentials, callback URLs, reconciliation and refund handling before enabling those methods.
- **Push notifications:** the in-app WebSocket feed works while the app is connected. Configure Firebase Cloud Messaging credentials and native device-token registration for push delivery when the app is backgrounded or closed.
- **SMS:** Africa's Talking configuration keys are present in the local environment, but delivery must be tested against the real sandbox/production account, sender ID and Ugandan phone numbers.
- **Maps:** the public OpenStreetMap tile, Photon geocoding and OSRM routing endpoints are suitable for development/testing only. For production traffic, use a compliant tile provider or self-host tiles, geocoding and routing; retain visible OpenStreetMap attribution.
- **Rider operations:** verify rider identity, licences, motorcycles and insurance before approving accounts. Set dispatch radius with `ZUGU_DISPATCH_RADIUS_KM`.

## Production release

- Use HTTPS and a production domain; set `DJANGO_DEBUG=false`, a strong `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, CORS/CSRF origins and production database/Redis credentials.
- Run migrations, configure backups, monitoring, error reporting, rate limits and incident-response contacts.
- Complete physical Android/iOS tests for GPS permission flows, background tracking, poor network conditions, WebSocket reconnects, emergency SOS and ride lifecycle transitions.
- Run payment-provider sandbox and live certification before showing mobile-money options to passengers.
- Confirm fare policy, platform commission, rider payout policy, cancellation/refund policy and legal/insurance requirements before launch.
