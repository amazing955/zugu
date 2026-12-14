from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from emergency.models import EmergencyAlert


class Command(BaseCommand):
    help = 'Purge location history for closed emergency alerts past the retention period.'

    def handle(self, *args, **options):
        retention_days = getattr(settings, 'EMERGENCY_LOCATION_RETENTION_DAYS', 365)
        if retention_days < 1:
            raise CommandError('EMERGENCY_LOCATION_RETENTION_DAYS must be at least one day.')
        cutoff = timezone.now() - timedelta(days=retention_days)
        terminal_alerts = EmergencyAlert.objects.filter(
            status__in=('RESOLVED', 'FALSE_ALARM', 'CANCELLED'),
            updated_at__lt=cutoff,
        ).filter(
            Q(locations__isnull=False)
            | Q(latitude__isnull=False)
            | Q(longitude__isnull=False)
        ).distinct()
        purged_updates = 0
        purged_alerts = 0
        with transaction.atomic():
            for emergency in terminal_alerts.select_for_update().iterator():
                purged_updates += emergency.locations.count()
                emergency.locations.all().delete()
                if emergency.latitude is not None or emergency.longitude is not None:
                    emergency.latitude = None
                    emergency.longitude = None
                    emergency.location_accuracy = None
                    emergency.last_known_location_at = None
                    emergency.save(update_fields=[
                        'latitude', 'longitude', 'location_accuracy',
                        'last_known_location_at', 'updated_at',
                    ])
                purged_alerts += 1
        self.stdout.write(self.style.SUCCESS(
            f'Purged locations for {purged_alerts} closed alert(s) '
            f'({purged_updates} location update(s)); alert and audit records were retained.'
        ))
