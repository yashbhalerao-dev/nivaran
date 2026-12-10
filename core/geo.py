"""Approximate map positions of the taluka headquarters in Nanded district (WGS84, decimal degrees).

Values are the coordinates printed on each town's Wikipedia page (Umri: a postal-code centroid), rounded as printed.
They place one marker per taluka on the hotspot map; they are not survey data. Only the names are looked up in the
dataset, so a taluka missing here is simply left off the map and listed in the table.
"""
TALUKA_POSITIONS = {
    "Ardhapur": (19.2833, 77.3833),
    "Bhokar": (19.2178, 77.6694),
    "Biloli": (18.7700, 77.7300),
    "Degloor": (18.5478, 77.5772),
    "Dharmabad": (18.9000, 77.8500),
    "Hadgaon": (19.4957, 77.6243),
    "Himayatnagar": (19.4264, 77.8689),
    "Kandhar": (18.9005, 77.2014),
    "Kinwat": (19.6060, 78.2008),
    "Loha": (18.9623, 77.1309),
    "Mahur": (19.8478, 77.9239),
    "Mudkhed": (19.1480, 77.5030),
    "Mukhed": (18.7008, 77.3628),
    "Naigaon": (18.8464, 77.5306),
    "Nanded": (19.1500, 77.3000),
    "Umri": (19.1167, 77.6247),
}
CENTRE = (19.1, 77.6)
DISTRICT_RADIUS_KM = 140  # generous: Nanded district is roughly 150 km across; a position beyond this is outside the service area


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in kilometres (haversine)."""
    from math import asin, cos, radians, sin, sqrt

    (la1, lo1), (la2, lo2) = a, b
    dla, dlo = radians(la2 - la1), radians(lo2 - lo1)
    h = sin(dla / 2) ** 2 + cos(radians(la1)) * cos(radians(la2)) * sin(dlo / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(h))


def valid_position(lat, lng) -> bool:
    try:
        return -90 <= float(lat) <= 90 and -180 <= float(lng) <= 180
    except (TypeError, ValueError):
        return False


def nearest_taluka(lat: float, lng: float) -> tuple[str, float]:
    """(taluka, km) whose headquarters is closest to the point. A hint for the form, not an address."""
    name, pos = min(TALUKA_POSITIONS.items(), key=lambda kv: distance_km((lat, lng), kv[1]))
    return name, distance_km((lat, lng), pos)


def position(taluka: str):
    return TALUKA_POSITIONS.get((taluka or "").strip())
