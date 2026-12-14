import secrets

from django.db import migrations, transaction


def create_existing_identifications(apps, schema_editor):
    RiderProfile = apps.get_model('riders', 'RiderProfile')
    PassengerProfile = apps.get_model('passengers', 'PassengerProfile')
    IdentificationProfile = apps.get_model('identification', 'IdentificationProfile')
    QRReference = apps.get_model('identification', 'QRReference')
    database = schema_editor.connection.alias

    profile_sets = (
        (RiderProfile, 'RIDER', 'ZUG-RID'),
        (PassengerProfile, 'PASSENGER', 'ZUG-PAS'),
    )
    for profile_model, role, prefix in profile_sets:
        profile_ids = profile_model.objects.using(database).filter(
            user__role=role,
        ).values_list('user_id', flat=True)
        for user_id in profile_ids.iterator():
            with transaction.atomic(using=database):
                identification = IdentificationProfile.objects.using(database).create(
                    user_id=user_id,
                    identification_type=role,
                )
                identification.identification_number = f'{prefix}-{identification.pk:06d}'
                identification.save(using=database, update_fields=['identification_number'])
                QRReference.objects.using(database).create(
                    identification_id=identification.pk,
                    reference=secrets.token_urlsafe(32),
                )


class Migration(migrations.Migration):

    dependencies = [
        ('identification', '0001_initial'),
        ('passengers', '0001_initial'),
        ('riders', '0002_motorcycle_photo_riderdocument_reviewed_at_and_more'),
    ]

    operations = [
        migrations.RunPython(create_existing_identifications, migrations.RunPython.noop),
    ]
