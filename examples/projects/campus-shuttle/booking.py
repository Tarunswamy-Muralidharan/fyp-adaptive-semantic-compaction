from fares import fare_for
from routes import load_routes


def reserve(route_code, party, taken, *, student=False, weekend=False):
    routes = load_routes()
    normalized = route_code.strip().upper()
    if normalized not in routes:
        raise ValueError(f"Unknown route code: {route_code}")
    route = routes[normalized]
    if party < 1 or not 0 <= taken <= route.capacity:
        raise ValueError("Check party size and the number of seats already taken.")

    free_seats = route.capacity - taken
    if party > free_seats:
        return {"route": route.name, "status": "waitlist", "short_by": party - free_seats}

    unit_fare = fare_for(route, student=student, weekend=weekend)
    return {
        "route": route.name,
        "status": "confirmed",
        "fare_per_person": unit_fare,
        "total": party * unit_fare,
        "seats_left": free_seats - party,
    }
