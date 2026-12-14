from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from config.redis import get_redis_configuration, validate_redis_url


class RedisConfigurationTests(SimpleTestCase):
    def test_authenticated_and_tls_redis_urls_are_supported(self):
        authenticated_url = 'redis://zugu-user:local-password@redis.internal:6379/2'
        tls_url = 'rediss://zugu-user:local-password@redis.internal:6380/0?ssl_cert_reqs=required'

        self.assertEqual(validate_redis_url(authenticated_url, 'ZUGU_REDIS_URL'), authenticated_url)
        self.assertEqual(validate_redis_url(tls_url, 'ZUGU_REDIS_URL'), tls_url)

    def test_rejects_malformed_redis_urls(self):
        for value in ('http://redis.internal', 'redis://', 'redis://redis.internal:not-a-port', 'redis://redis.internal/db'):
            with self.subTest(value=value):
                with self.assertRaises(ImproperlyConfigured):
                    validate_redis_url(value, 'ZUGU_REDIS_URL')

    def test_development_defaults_to_local_redis(self):
        configuration = get_redis_configuration(True, environ={})

        self.assertEqual(configuration['channel_url'], 'redis://127.0.0.1:6379/0')
        self.assertEqual(configuration['broker_url'], 'redis://127.0.0.1:6379/1')
        self.assertEqual(configuration['result_backend'], 'redis://127.0.0.1:6379/2')

    def test_production_requires_explicit_redis_and_supports_overrides(self):
        with self.assertRaisesMessage(ImproperlyConfigured, 'ZUGU_REDIS_URL must be set'):
            get_redis_configuration(False, environ={})

        configuration = get_redis_configuration(False, environ={
            'ZUGU_REDIS_URL': 'rediss://redis.internal:6380/0',
            'CELERY_BROKER_URL': 'rediss://redis.internal:6380/1',
            'CELERY_RESULT_BACKEND': 'rediss://redis.internal:6380/2',
        })
        self.assertEqual(configuration['channel_url'], 'rediss://redis.internal:6380/0')
        self.assertEqual(configuration['broker_url'], 'rediss://redis.internal:6380/1')
        self.assertEqual(configuration['result_backend'], 'rediss://redis.internal:6380/2')
