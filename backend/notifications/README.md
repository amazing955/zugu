# Notifications

## API

Private REST endpoints require `Authorization: Bearer <access-token>`.

- `GET /api/notifications/` — list notifications; supports `page`, `page_size`, `type`, `is_read`, and `archived`.
- `GET /api/notifications/<id>/` — retrieve an owned notification.
- `PATCH /api/notifications/<id>/read/` — mark it read.
- `POST /api/notifications/read-all/` — mark all owned notifications read.
- `PATCH /api/notifications/<id>/archive/` — archive it without deleting history.
- `GET /api/notifications/unread-count/` — get unread, unarchived count.
- `GET|PATCH /api/notifications/preferences/` — manage the authenticated user's preferences.
- `POST|GET /api/notifications/devices/` — register and list devices. Device tokens are write-only.
- `DELETE /api/notifications/devices/<id>/` — remove an owned device.
- `POST /api/notifications/devices/<id>/deactivate/` — deactivate an owned device.

Staff-only announcement and statistics APIs are under `/api/notifications/admin/`.

## WebSocket

Connect to `wss://<host>/ws/notifications/?token=<JWT>` or provide a Bearer authorization header where supported. The socket is bound to the authenticated user; clients cannot select a group. Messages indicate channel-layer dispatch, not that a notification was read. Use the REST API to change read/archive state.

## Firebase Cloud Messaging

Set `FIREBASE_ENABLED=True`, `FIREBASE_PROJECT_ID`, and `FIREBASE_CREDENTIALS_PATH` in the environment. The credentials path must point to a Firebase service-account file mounted outside source control. Never commit that file. When Firebase is disabled or not configured, in-app storage and WebSocket delivery remain available.

Push delivery is queued through Celery after the notification transaction commits. Duplicate notification records are prevented by the existing deduplication key; a retried task skips a push delivery already recorded as `SENT`. Temporary task failures use bounded exponential retries, late acknowledgements, and task timeouts. Enqueue and delivery failures remain recorded in `NotificationDelivery`; a task is not reported as successful when the provider fails.

## Redis, Channels, and Celery deployment

`channels`, `channels-redis`, `daphne`, and `celery` are already declared in `requirements.txt`. Daphne provides an ASGI server; it does not provide cross-process message sharing. For production, every ASGI worker and Celery worker must use the same reachable Redis service so private channel groups can communicate across processes.

- Use a private managed Redis service for production, or install Redis locally for development (for example, `sudo apt install redis-server` on Debian/Ubuntu). Start the local service with `sudo systemctl start redis-server`; check it with `redis-cli ping`.
- Set `ZUGU_REDIS_URL` to `redis://host:6379/0`; authenticated URLs such as `redis://:password@host:6379/0` and TLS URLs using `rediss://` are supported. Keep credentials in the deployment secret manager, not source control. For Celery TLS endpoints, configure the TLS options required by your Redis provider/client, such as `ssl_cert_reqs=required` where supported.
- `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` default to database `/1` and `/2` on the `ZUGU_REDIS_URL` endpoint, respectively. Set them explicitly to use different managed endpoints. Django rejects missing/invalid Redis URLs in production (`DJANGO_DEBUG=False`) with a configuration error.
- Set `DJANGO_DEBUG=False`, a deployment-only `DJANGO_SECRET_KEY`, and comma-separated `DJANGO_ALLOWED_HOSTS` in production. Development defaults to the in-memory Channels layer and eager Celery execution when no `ZUGU_REDIS_URL` is supplied. When Redis is explicitly configured, Celery defaults to queued execution; set `CELERY_TASK_ALWAYS_EAGER=True` only for local development without a worker. `backend/.env.example` shows non-secret local values; it is not automatically loaded by Django.
- Start the ASGI application with Daphne, for example: `daphne -b 0.0.0.0 -p 8001 config.asgi:application` from `backend/`. Use a reverse proxy/load balancer configured for WebSocket upgrades and keep the shared Redis channel layer enabled.
- Start a worker with `celery -A config worker --loglevel=INFO --concurrency=4` from `backend/`. Monitor worker health and task failures with Celery events and a secured monitoring tool such as Flower; restrict monitoring endpoints and credentials.

Ordinary automated tests use Channels' in-memory layer and mocked/eager Celery execution; they do not prove connectivity to Redis or multi-worker delivery. Run a separate integration test against the same Redis service configured for deployment before release.
