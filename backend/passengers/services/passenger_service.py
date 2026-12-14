from django.db import transaction
from django.db.models import Count

from passengers.models import PassengerProfile


def generate_passenger_id():
    count = PassengerProfile.objects.exclude(passenger_id='').count()
    while True:
        count += 1
        passenger_id = f"ZUGU-P-{count:06d}"
        if not PassengerProfile.objects.filter(passenger_id=passenger_id).exists():
            return passenger_id


@transaction.atomic
def create_passenger_profile(user, validated_data):
    if user.role != 'PASSENGER':
        raise ValueError("Only passenger accounts can create passenger profiles.")
    if hasattr(user, 'passenger_profile'):
        raise ValueError("A passenger profile already exists.")
    return PassengerProfile.objects.create(
        user=user,
        passenger_id=generate_passenger_id(),
        **validated_data
    )


def profile_completion(passenger):
    fields = (
        passenger.date_of_birth,
        passenger.gender,
        passenger.address,
        passenger.district,
        passenger.sub_county,
        passenger.bio,
    )
    completed = sum(bool(value) for value in fields)
    if passenger.emergency_contacts.exists():
        completed += 1
    percentage = int(completed / 7 * 100)
    return {
        'percentage': percentage,
        'is_complete': percentage >= 80,
    }
