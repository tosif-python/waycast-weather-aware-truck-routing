"""End-to-end DRF tests with synthetic provider JSON only."""
from datetime import datetime

import pytest

import planning
from providers import http, open_meteo, tomtom
from .test_providers import NOW, hourly, path

URL = "/api/routes/plan/"
REQUEST = {"origin": "A", "destination": "B", "departure": "2030-05-02T17:15:00+05:00",
           "load_lb": 32000, "interval_mi": 10}


class Clock(datetime):
    @classmethod
    def now(cls, tz):
        return NOW


@pytest.fixture(autouse=True)
def mock_providers(monkeypatch):
    monkeypatch.setattr(planning, "datetime", Clock)
    monkeypatch.setenv("TOMTOM_API_KEY", "mock-only")
    monkeypatch.setattr(http, "build_opener", lambda *_: pytest.fail("Unexpected network access"))
    routes = [path(), path()]
    rows = [hourly() for _ in range(3)]
    def mock(provider, url, params, ttl):
        if "geocode" in url:
            lat = 40 if url.endswith("/A.json") else 40.3
            return {"results": [{"position": {"lat": lat, "lon": -74}}]}
        if "calculateRoute" in url:
            assert params["departAt"] == "2030-05-02T12:15:00Z"
            return {"routes": routes}
        return rows
    monkeypatch.setattr(tomtom, "get_json", mock)
    monkeypatch.setattr(open_meteo, "get_json", mock)
    return routes, rows


def post(client, **changes):
    response = client.post(URL, {**REQUEST, **changes}, content_type="application/json")
    assert b"mock-only" not in response.content
    return response


@pytest.mark.parametrize("destination", ["A", "Alias for A"])
def test_same_geocoded_point_stops_before_routing(client, monkeypatch, destination):
    point = tomtom.geocode("A")
    monkeypatch.setattr(tomtom, "geocode", lambda address: point)
    monkeypatch.setattr(tomtom, "routes", lambda *_: pytest.fail("Unexpected routing request"))
    response = post(client, destination=destination)
    assert response.status_code == 422
    assert response.json() == {"error": "same_location"}


def test_real_adapters_mock_payloads(client):
    response = post(client)
    assert response.status_code == 200
    body = response.json()
    route, = body["routes"]
    assert body["recommendation"]["route_id"] == route["id"]
    assert route["geometry"][0] == [40, -74]
    assert route["duration_seconds"] == 3600
    assert sum(route["summary"]["miles"].values()) == pytest.approx(route["distance_mi"])
    start, middle, end = route["checkpoints"]
    assert start["eta"] == "2030-05-02T12:15:00Z"
    assert start["weather"]["forecast_time"] == "2030-05-02T13:00:00Z"
    assert start["risk"] == "MODERATE"
    assert middle["eta"] == middle["weather"]["forecast_time"] == "2030-05-02T13:00:00Z"
    assert end["weather"]["forecast_time"] == "2030-05-02T14:00:00Z"
    slider = body["slider"]
    assert slider["anchor_utc"] == "2030-05-02T12:00:00Z"
    assert len(slider["hours"]) == 49
    samples = slider["locations"][start["slider_index"]]["samples"]
    assert samples[0]["wind_mph"] == 55 and samples[48] is None
    assert route["summary"]["eligible"]


@pytest.mark.parametrize("condition", ["missing", "blocked", "null"])
def test_exclusions(client, mock_providers, condition):
    _, rows = mock_providers
    if condition == "missing":
        rows[-1]["hourly"]["time"][-1] = "2030-05-02T15:00"
    if condition == "blocked":
        rows[0]["hourly"]["wind_speed_10m"][1] = 75
    if condition == "null":
        rows[1]["hourly"]["showers"][1] = None
    body = post(client).json()
    assert body["recommendation"]["route_id"] is None
    assert body["recommendation"]["reason"]
    summary = body["routes"][0]["summary"]
    assert summary["blocked"] == (condition == "blocked")
    assert summary["complete"] == (condition == "blocked")


def test_three_alternatives(client, mock_providers):
    routes, rows = mock_providers
    routes[:] = [path(), path(40.2), path(40.25)]
    rows.extend([hourly(), hourly()])
    body = post(client).json()
    assert len(body["routes"]) == 3
    assert len(body["slider"]["locations"]) == 5
    assert "tie" in body["recommendation"]["reason"]


def test_reason_compares_runner_up(client, mock_providers):
    routes, rows = mock_providers
    routes[1] = path(40.2)
    rows.append(hourly())
    rows[-1]["hourly"]["rain"][1] = 15
    decision = post(client).json()["recommendation"]
    assert decision["route_id"] == "route-1"
    assert "Fewer SEVERE miles" in decision["reason"]


@pytest.mark.parametrize("params", [
    {"departure": "2030-05-02T12:15"}, {"departure": "2000-01-01T00:00Z"},
    {"origin": ""}, {"destination": 1}, {"load_lb": -1}, {"load_lb": "100"},
    {"load_lb": True}, {"interval_mi": 30}, {"load_kg": 12},
    {"departure": "2030-05-02T12:15:00.0000009Z"},
    {"departure": "2030-05-02T12:15:00,0000001+00:00"},
])
def test_bad_inputs(client, params):
    assert post(client, **params).status_code == 400


def test_missing_key(client, monkeypatch):
    monkeypatch.delenv("TOMTOM_API_KEY")
    response = post(client)
    assert response.status_code == 503 and response.json() == {"error": "tomtom_not_configured"}


def test_empty_routes(client, mock_providers):
    mock_providers[0].clear()
    assert post(client).status_code == 422


def test_provider_error_sanitized(client, monkeypatch):
    def broken(*args):
        raise ValueError("mock-only")
    monkeypatch.setattr(tomtom, "get_json", broken)
    response = post(client)
    assert response.status_code == 502 and response.json() == {"error": "tomtom_malformed"}
