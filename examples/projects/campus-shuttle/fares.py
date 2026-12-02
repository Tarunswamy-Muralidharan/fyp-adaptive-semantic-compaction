LONG_TRIP_KM = 10
LONG_TRIP_SURCHARGE = 15
STUDENT_DISCOUNT_PERCENT = 25
WEEKEND_SURCHARGE = 10


def fare_for(route, *, student=False, weekend=False):
    amount = route.base_fare
    if route.distance_km > LONG_TRIP_KM:
        amount += LONG_TRIP_SURCHARGE
    if student:
        amount -= amount * STUDENT_DISCOUNT_PERCENT // 100
    if weekend:
        amount += WEEKEND_SURCHARGE
    return amount
