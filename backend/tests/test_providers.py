"""All responses and locations here are synthetic. No external requests."""
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from urllib.error import HTTPError

import pytest
from django.core.cache import cache

from providers import http, open_meteo, tomtom
from providers.http import ProviderError
from routing.geometry import Vertex, checkpoints
from routing.risk import hour_end

NOW = datetime(2030, 5, 2, 12, tzinfo=UTC)


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    cache.clear()
    monkeypatch.setenv("TOMTOM_API_KEY", "mock-only")
    monkeypatch.setattr(http.time, "sleep", lambda _: None)
    monkeypatch.setattr(http, "build_opener", lambda *_: pytest.fail("Unexpected network access"))
    yield
    cache.clear()


def path(mid=40.1):
    return {
        "summary": {"lengthInMeters": 32186.88, "travelTimeInSeconds": 3600},
        "legs": [{"points": [{"latitude": lat, "longitude": -74}
                             for lat in (40, mid, 40.3)]}],
        "progress": [{"pointIndex": i, "distanceInMeters": meters, "travelTimeInSeconds": sec}
                     for i, meters, sec in [(0, 0, 0), (1, 16093.44, 2700), (2, 32186.88, 3600)]],
    }


def hourly():
    return {"utc_offset_seconds": 0,
            "hourly_units": {"wind_speed_10m": "km/h", "rain": "mm", "showers": "mm", "snowfall": "cm"},
            "hourly": {"time": ["2030-05-02T12:00", "2030-05-02T13:00", "2030-05-02T14:00"],
                       "wind_speed_10m": [88.51392, 40.2336, 0], "rain": [0, 2, 0],
                       "showers": [0, .54, 0], "snowfall": [0, 1.27, 0]}}


def test_geocode_and_routing(monkeypatch):
    def mock(provider, url, params, ttl):
        if "geocode" in url:
            assert url.endswith("/A%2FB%20City.json")
            return {"results": [{"position": {"lat": 40, "lon": -74}}]}
        assert url.endswith("/40,-74:40.3,-74/json")
        assert params["travelMode"] == "truck" and params["maxAlternatives"] == 2
        assert params["departAt"] == "2030-05-02T12:00:00Z"
        assert "vehicleWeight" not in params
        assert params["extendedRouteRepresentation"] == ["distance", "travelTime"]
        return {"routes": [path(), path(), path(40.2)]}
    monkeypatch.setattr(tomtom, "get_json", mock)
    start = tomtom.geocode("A/B City")
    routes = tomtom.routes(start, Vertex(40.3, -74), NOW)
    assert len(routes) == 2
    points = checkpoints(routes[0], interval_mi=10, departure=NOW)
    assert len(points) == 3
    assert points[1].lat == pytest.approx(40.1)
    assert points[1].eta == NOW + timedelta(minutes=45)
    assert points[-1].miles == pytest.approx(20)


def test_total_only_with_duplicate_vertex(monkeypatch):
    route = path()
    del route["progress"]
    points = route["legs"][0]["points"]
    points.insert(1, points[0])
    monkeypatch.setattr(tomtom, "get_json", lambda *args: {"routes": [route]})
    vertices, = tomtom.routes(Vertex(40, -74), Vertex(40.3, -74), NOW)
    assert len(vertices) == 3
    assert vertices[1].miles == pytest.approx(20 / 3)
    assert checkpoints(vertices, interval_mi=10, departure=NOW)[1].eta == NOW + timedelta(minutes=30)


@pytest.mark.parametrize("field,value", [("pointIndex", 8), ("travelTimeInSeconds", -2),
                                         ("distanceInMeters", 30000)])
def test_inconsistent_progress(monkeypatch, field, value):
    route = path()
    route["progress"][-1][field] = value
    monkeypatch.setattr(tomtom, "get_json", lambda *args: {"routes": [route]})
    with pytest.raises(ProviderError, match="tomtom_malformed"):
        tomtom.routes(Vertex(40, -74), Vertex(40.3, -74), NOW)


@pytest.mark.parametrize("payload,code", [({}, "tomtom_malformed"), ({"results": []}, "location_not_found"),
    ({"results": [{"position": {"lat": 95, "lon": 0}}]}, "tomtom_malformed")])
def test_bad_geocode(monkeypatch, payload, code):
    monkeypatch.setattr(tomtom, "get_json", lambda *args: payload)
    with pytest.raises(ProviderError, match=code):
        tomtom.geocode("A")


def test_normalization_and_utc():
    row = open_meteo._series(hourly())
    eta = datetime.fromisoformat("2030-05-02T17:05:00+05:00")
    assert hour_end(NOW) == NOW
    assert row[NOW].wind_mph == 55
    w = row[hour_end(eta)]
    assert w.valid_at == NOW + timedelta(hours=1)
    assert w.matches(eta) and not w.matches(NOW)
    assert (w.wind_mph, w.rain_in_h, w.snow_in_h) == (25, .1, .5)


def test_batched_and_deduplicated(monkeypatch):
    batches = []
    def mock(provider, url, params, ttl):
        assert params["timezone"] == "GMT"
        assert params["end_date"] == "2030-05-17"
        size = len(params["latitude"].split(","))
        batches.append(size)
        return [hourly() for _ in range(size)] if size > 1 else hourly()
    monkeypatch.setattr(open_meteo, "get_json", mock)
    locations = [(i, -74) for i in range(21)] + [(0, -74)]
    output = open_meteo.forecasts(locations, NOW, NOW + timedelta(days=20))
    assert batches == [20, 1] and len(output) == 21


@pytest.mark.parametrize("error", ["unit", "short", "time", "offset", "nan", "batch"])
def test_bad_weather(monkeypatch, error):
    row = hourly()
    if error == "unit":
        row["hourly_units"]["snowfall"] = "mm"
    if error == "short":
        row["hourly"]["rain"].pop()
    if error == "time":
        row["hourly"]["time"][0] = "bad"
    if error == "offset":
        row["utc_offset_seconds"] = 3600
    if error == "nan":
        row["hourly"]["wind_speed_10m"][0] = float("nan")
    monkeypatch.setattr(open_meteo, "get_json", lambda *args: [] if error == "batch" else row)
    with pytest.raises(ProviderError, match="open_meteo_malformed"):
        open_meteo.forecasts([(40, -74)], NOW, NOW)


@pytest.mark.parametrize("status,expected,calls", [(429, 429, 1), (503, 502, 2), (403, 503, 1),
                                                   (408, 504, 2)])
def test_provider_failures(monkeypatch, status, expected, calls):
    opener = MagicMock()
    monkeypatch.setattr(http, "build_opener", lambda *_: opener)
    opener.open.side_effect = (TimeoutError("mock-only") if status == 408 else
                               HTTPError("mock-only", status, "mock-only", {}, None))
    with pytest.raises(ProviderError) as exc:
        tomtom.geocode("city")
    assert exc.value.status == expected and "mock-only" not in str(exc.value)
    assert opener.open.call_count == calls and opener.open.call_args.kwargs["timeout"] == 6


def test_cache(monkeypatch):
    opener = MagicMock()
    monkeypatch.setattr(http, "build_opener", lambda *_: opener)
    opener.open.return_value.__enter__.return_value.read.return_value = (
        b'{"results":[{"position":{"lat":40,"lon":-74}}]}')
    assert tomtom.geocode("city") == tomtom.geocode("city")
    assert opener.open.call_count == 1
