from bisect import bisect_left
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from math import atan2, cos, degrees, hypot, isclose, pi, radians, sin

from .validation import number, utc

EARTH_RADIUS_MI = 6371.0088 / 1.609344


@dataclass(frozen=True)
class Vertex:
    lat: float
    lon: float
    miles: float | None = None  # cumulative, if supplied by the routing provider
    seconds: float | None = None  # cumulative elapsed time

    def __post_init__(self):
        number(self.lat, "latitude", -90, 90)
        number(self.lon, "longitude", -180, 180)
        if self.miles is not None:
            number(self.miles, "cumulative miles")
        if self.seconds is not None:
            number(self.seconds, "cumulative seconds")


@dataclass(frozen=True)
class Checkpoint:
    lat: float
    lon: float
    miles: float
    eta: datetime

    def __post_init__(self):
        number(self.lat, "latitude", -90, 90)
        number(self.lon, "longitude", -180, 180)
        number(self.miles, "checkpoint miles")
        utc(self.eta)


def _arc(a, b):
    """Central angle and initial bearing of the shorter great-circle arc."""
    start, end = radians(a.lat), radians(b.lat)
    delta = radians(b.lon - a.lon)
    east = sin(delta) * cos(end)
    north = cos(start) * sin(end) - sin(start) * cos(end) * cos(delta)
    dot = sin(start) * sin(end) + cos(start) * cos(end) * cos(delta)
    angle = atan2(hypot(east, north), dot)
    if angle < 1e-14 or pi - angle < 1e-14:
        raise ValueError("Remove coincident or antipodal adjacent vertices")
    return angle, atan2(east, north)


def _position(a, b, arc, fraction):
    if fraction == 0:
        return a.lat, a.lon
    if fraction == 1:
        return b.lat, b.lon
    angle, bearing = arc
    step = angle * fraction
    lat = radians(a.lat)
    x = cos(lat) * cos(step) - sin(lat) * sin(step) * cos(bearing)
    y = sin(step) * sin(bearing)
    z = sin(lat) * cos(step) + cos(lat) * sin(step) * cos(bearing)
    return degrees(atan2(z, hypot(x, y))), (a.lon + degrees(atan2(y, x)) + 180) % 360 - 180


def _distances(points, arcs):
    miles = [p.miles for p in points]
    if all(m is None for m in miles):
        miles = [0.0]
        for angle, _ in arcs:
            miles.append(miles[-1] + angle * EARTH_RADIUS_MI)
    if None in miles or miles[0] != 0 or any(a >= b for a, b in pairwise(miles)):
        raise ValueError("Cumulative miles must start at zero and strictly increase")
    return miles


def _timeline(points, miles, total_seconds):
    if total_seconds is not None:
        number(total_seconds, "total seconds")
    if points[0].seconds not in (None, 0):
        raise ValueError("Elapsed time must start at zero")
    last = points[-1].seconds
    if last is not None and total_seconds not in (None, last):
        raise ValueError("Inconsistent total time")
    end = last if last is not None else total_seconds
    if end is None or end <= 0:
        raise ValueError("Positive total seconds required")
    anchors = [(0, 0)]
    anchors.extend((m, p.seconds) for m, p in zip(miles[1:-1], points[1:-1])
                   if p.seconds is not None)
    anchors.append((miles[-1], end))
    if any(a[1] > b[1] for a, b in pairwise(anchors)):
        raise ValueError("Cumulative time cannot decrease")
    return tuple(zip(*anchors))


def checkpoints(vertices, *, interval_mi, departure, total_seconds=None):
    """Sample a supplied polyline. Interpolate time between known elapsed times."""
    start = utc(departure)
    if number(interval_mi, "interval miles") not in (10, 25, 50):
        raise ValueError("Interval must be 10, 25 or 50 miles")
    if not isinstance(vertices, (tuple, list)) or len(vertices) < 2:
        raise ValueError("A route requires at least two vertices")
    if not all(isinstance(p, Vertex) for p in vertices):
        raise ValueError("Expected Vertex objects")
    arcs = [_arc(a, b) for a, b in pairwise(vertices)]
    miles = _distances(vertices, arcs)
    anchors, times = _timeline(vertices, miles, total_seconds)
    try:
        arrival = start + timedelta(seconds=times[-1])
    except OverflowError as exc:
        raise ValueError("Arrival outside datetime range") from exc
    if arrival <= start:
        raise ValueError("Duration below timestamp resolution")

    result = [Checkpoint(vertices[0].lat, vertices[0].lon, 0, start)]
    for index in range(1, int(miles[-1] / interval_mi) + 1):
        distance = index * interval_mi
        if distance >= miles[-1] or isclose(distance, miles[-1], abs_tol=1e-9, rel_tol=0):
            break
        i = bisect_left(miles, distance)
        fraction = (distance - miles[i-1]) / (miles[i] - miles[i-1])
        lat, lon = _position(vertices[i-1], vertices[i], arcs[i-1], fraction)
        j = bisect_left(anchors, distance)
        progress = (distance - anchors[j-1]) / (anchors[j] - anchors[j-1])
        elapsed = times[j-1] + progress * (times[j] - times[j-1])
        result.append(Checkpoint(lat, lon, distance, start + timedelta(seconds=elapsed)))
    result.append(Checkpoint(vertices[-1].lat, vertices[-1].lon, miles[-1], arrival))
    return tuple(result)
