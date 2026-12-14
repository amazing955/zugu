from django.utils import timezone


def validate_location(latitude, longitude, accuracy=None, speed=None):
    if latitude < -90 or latitude > 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if longitude < -180 or longitude > 180:
        raise ValueError("Longitude must be between -180 and 180.")
    if accuracy is not None and accuracy < 0:
        raise ValueError("Accuracy cannot be negative.")
    if speed is not None and speed < 0:
        raise ValueError("Speed cannot be negative.")


def is_location_update_allowed(trip, latest_location):
    if latest_location is None:
        return True
    elapsed = timezone.now() - latest_location.created_at
    return elapsed.total_seconds() >= 3
