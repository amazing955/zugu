import os
from urllib.parse import urlsplit, urlunsplit

from django.core.exceptions import ImproperlyConfigured


DEVELOPMENT_REDIS_URL = 'redis://127.0.0.1:6379/0'


def validate_redis_url(value, setting_name):
    if not value or value != value.strip():
        raise ImproperlyConfigured(f'{setting_name} must be a valid redis:// or rediss:// URL.')

    try:
        parsed = urlsplit(value)
        parsed.port
    except ValueError as exc:
        raise ImproperlyConfigured(
            f'{setting_name} must be a valid redis:// or rediss:// URL.'
        ) from exc

    if (
        parsed.scheme not in {'redis', 'rediss'}
        or not parsed.hostname
        or (parsed.path not in {'', '/'} and not parsed.path[1:].isdigit())
        or parsed.fragment
    ):
        raise ImproperlyConfigured(
            f'{setting_name} must be a valid redis:// or rediss:// URL.'
        )

    return value


def redis_url_for_database(redis_url, database):
    parsed = urlsplit(redis_url)
    return urlunsplit(parsed._replace(path=f'/{database}'))


def get_redis_configuration(debug, environ=None):
    environment = os.environ if environ is None else environ
    configured_url = environment.get('ZUGU_REDIS_URL')
    if not debug and not configured_url:
        raise ImproperlyConfigured(
            'ZUGU_REDIS_URL must be set when DJANGO_DEBUG is false.'
        )

    channel_url = validate_redis_url(
        configured_url or DEVELOPMENT_REDIS_URL,
        'ZUGU_REDIS_URL',
    )
    broker_url = validate_redis_url(
        environment.get('CELERY_BROKER_URL')
        or redis_url_for_database(channel_url, 1),
        'CELERY_BROKER_URL',
    )
    result_backend = validate_redis_url(
        environment.get('CELERY_RESULT_BACKEND')
        or redis_url_for_database(channel_url, 2),
        'CELERY_RESULT_BACKEND',
    )

    return {
        'channel_url': channel_url,
        'broker_url': broker_url,
        'result_backend': result_backend,
    }
