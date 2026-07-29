"""
VigilNetra Geospatial Utilities.
Haversine distance calculation, speed conversions, and bearing calculations.
"""

import math


def calculate_haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates distance between two GPS lat/lon points in kilometers."""
    R = 6371.0  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return float(R * c)


def calculate_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates bearing heading angle in degrees between two GPS points."""
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlon = lon2 - lon1
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    initial_bearing = math.atan2(x, y)
    bearing_deg = (math.degrees(initial_bearing) + 360) % 360
    return float(bearing_deg)


def kmh_to_mps(speed_kmh: float) -> float:
    """Converts km/h to m/s."""
    return float(speed_kmh / 3.6)


def calculate_vector_magnitude_3d(x: float, y: float, z: float) -> float:
    """Calculates 3D vector magnitude magnitude = sqrt(x^2 + y^2 + z^2)."""
    return float(math.sqrt(x**2 + y**2 + z**2))
