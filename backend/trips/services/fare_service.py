from decimal import Decimal
from math import radians, sin, cos, asin, sqrt


BASE_FARE = Decimal('500')
PER_KILOMETRE = Decimal('800')
MINIMUM_FARE = Decimal('1500')
ROAD_DISTANCE_FACTOR = Decimal('1.25')


def haversine_km(origin_lat, origin_lng, destination_lat, destination_lng):
    lat1, lng1, lat2, lng2 = map(
        lambda value: radians(float(value)),
        (origin_lat, origin_lng, destination_lat, destination_lng),
    )
    lat_delta = lat2 - lat1
    lng_delta = lng2 - lng1
    distance = 2 * 6371 * asin(sqrt(
        sin(lat_delta / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(lng_delta / 2) ** 2
    ))
    return Decimal(str(distance)).quantize(Decimal('0.01'))


def calculate_estimated_fare(origin_lat, origin_lng, destination_lat, destination_lng):
    straight_line_distance = haversine_km(
        origin_lat, origin_lng, destination_lat, destination_lng,
    )
    estimated_road_distance = (
        straight_line_distance * ROAD_DISTANCE_FACTOR
    ).quantize(Decimal('0.01'))
    fare = (
        BASE_FARE + estimated_road_distance * PER_KILOMETRE
    ).quantize(Decimal('0.01'))
    return max(fare, MINIMUM_FARE), estimated_road_distance
