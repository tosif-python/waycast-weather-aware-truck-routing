import os
from itertools import pairwise
from urllib.parse import quote

from routing.geometry import Vertex, _arc
from routing.validation import number, utc
from .http import ProviderError, checked, get_json

BASE = "https://api.tomtom.com"
METERS_PER_MILE = 1609.344


def _key():
    key = os.environ.get("TOMTOM_API_KEY", "").strip()
    if not key:
        raise ProviderError("tomtom_not_configured", 503)
    return key


@checked("tomtom")
def geocode(address):
    data = get_json("tomtom", BASE + "/search/2/geocode/" + quote(address, safe="") + ".json",
                    {"key": _key(), "limit": 1}, 3600)
    results = data["results"]
    if results == []:
        raise ProviderError("location_not_found", 422)
    point = results[0]["position"]
    return Vertex(point["lat"], point["lon"])


def _vertices(route, meters, seconds):
    # A direct origin/destination query has one leg and no intermediate waypoints.
    leg, = route["legs"]
    points = []
    indices = []
    for p in leg["points"]:
        vertex = Vertex(p["latitude"], p["longitude"])
        if not points or vertex != points[-1]:
            points.append(vertex)
        indices.append(len(points) - 1)
    if len(points) < 2:
        raise ValueError
    lengths = [0.]
    for a, b in pairwise(points):
        lengths.append(lengths[-1] + _arc(a, b)[0])

    anchors = [(0, 0., 0.)]
    if "progress" in route:
        progress = route["progress"]
        if not isinstance(progress, list) or len(progress) < 2:
            raise ValueError
        anchors = []
        previous = -1
        for item in progress:
            i = item["pointIndex"]
            if type(i) is not int or not previous < i < len(indices):
                raise ValueError
            previous = i
            anchor = (indices[i], number(item["distanceInMeters"], "meters", 0, meters),
                      number(item["travelTimeInSeconds"], "seconds", 0, seconds))
            if not anchors or anchor != anchors[-1]:
                anchors.append(anchor)
        if anchors[0] != (0, 0, 0) or anchors[-1] != (len(points)-1, meters, seconds):
            raise ValueError
    else:
        anchors.append((len(points)-1, meters, seconds))

    result = [Vertex(points[0].lat, points[0].lon, 0, 0)]
    for (a, da, ta), (b, db, tb) in pairwise(anchors):
        if b <= a or db <= da or tb < ta:
            raise ValueError
        for i in range(a+1, b+1):
            fraction = (lengths[i] - lengths[a]) / (lengths[b] - lengths[a])
            distance = db if i == b else da + fraction * (db - da)
            result.append(Vertex(points[i].lat, points[i].lon, distance / METERS_PER_MILE,
                                 tb if i == b else None))
    return result


@checked("tomtom")
def routes(origin, destination, departure):
    coords = f"{origin.lat},{origin.lon}:{destination.lat},{destination.lon}"
    data = get_json("tomtom", f"{BASE}/routing/1/calculateRoute/{coords}/json", {
        "key": _key(), "travelMode": "truck", "maxAlternatives": 2,
        "departAt": utc(departure).isoformat().replace("+00:00", "Z"),
        "routeRepresentation": "polyline",
        "extendedRouteRepresentation": ["distance", "travelTime"],
    }, 120)
    if data["routes"] == []:
        raise ProviderError("no_route_found", 422)
    if not isinstance(data["routes"], list):
        raise ValueError
    unique = {}
    for route in data["routes"]:
        summary = route["summary"]
        meters = number(summary["lengthInMeters"], "meters", 1, 100_000_000)
        seconds = number(summary["travelTimeInSeconds"], "seconds", 1, 31_536_000)
        vertices = _vertices(route, meters, seconds)
        key = tuple((v.lat, v.lon) for v in vertices)
        unique.setdefault(key, vertices)
        if len(unique) == 3:
            break
    return list(unique.values())
