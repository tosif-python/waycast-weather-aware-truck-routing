"""Synthetic interrupted provider calls and long routes. No network traffic."""
import json
import ssl
from http.client import IncompleteRead
from unittest.mock import MagicMock, call
from urllib.error import HTTPError, URLError

import pytest
from django.core.cache import cache

from providers import http, tomtom
from routing.geometry import Vertex, checkpoints
from .test_providers import NOW, path


@pytest.fixture
def transport(monkeypatch):
    cache.clear()
    monkeypatch.setenv("TOMTOM_API_KEY", "synthetic-only")
    opener = MagicMock()
    monkeypatch.setattr(http, "build_opener", lambda *_: opener)
    sleep = MagicMock()
    monkeypatch.setattr(http.time, "sleep", sleep)
    yield opener, sleep
    cache.clear()


def request_routes():
    return tomtom.routes(Vertex(40, -74), Vertex(40.3, -74), NOW)


@pytest.mark.parametrize("failure", [
    URLError(ConnectionResetError(10054, "synthetic-only")),
    IncompleteRead(b"synthetic-only"),
    HTTPError("synthetic-only", 503, "synthetic-only", {}, None),
])
def test_two_transient_failures_then_success_and_cache(transport, failure):
    opener, sleep = transport
    handle = MagicMock()
    handle.__enter__.return_value.read.return_value = json.dumps({"routes": [path()]}).encode()
    opener.open.side_effect = [failure, failure, handle]
    routes = request_routes()
    assert routes == request_routes()
    assert len(routes) == 1
    assert len({c.args[0].full_url for c in opener.open.call_args_list}) == 1
    assert opener.open.call_count == 3
    assert sleep.call_args_list == [call(1), call(3)]


@pytest.mark.parametrize("failure,expected", [
    (ssl.SSLCertVerificationError(1, "synthetic-only"), "certificate_error"),
    (PermissionError(13, "synthetic-only"), "permission_denied"),
    (HTTPError("synthetic-only", 429, "synthetic-only", {}, None), None),
    (HTTPError("synthetic-only", 403, "synthetic-only", {}, None), None),
])
def test_no_retry_permanent_errors_or_rate_limits(transport, failure, expected):
    opener, sleep = transport
    opener.open.side_effect = failure
    with pytest.raises(http.ProviderError) as exc:
        request_routes()
    assert opener.open.call_count == 1
    sleep.assert_not_called()
    if expected:
        assert exc.value.diagnostic["category"] == expected


def test_drf_reports_sanitized_stage_after_exhaustion(transport, client, monkeypatch):
    opener, sleep = transport
    monkeypatch.setattr(tomtom, "geocode", lambda address: Vertex(40 if address == "A" else 41, -74))
    response = opener.open.return_value.__enter__.return_value
    response.status = 200
    response.read.side_effect = IncompleteRead(b"synthetic-only")
    result = client.post("/api/routes/plan/", {
        "origin": "A", "destination": "B", "departure": "2090-01-01T01:00:00Z",
        "load_lb": 32000, "interval_mi": 25,
    }, content_type="application/json")
    assert result.status_code == 502
    assert result.json() == {"error": "tomtom_unavailable", "diagnostic": {
        "operation": "routing", "stage": "body", "category": "incomplete_read",
        "upstream_status": 200, "attempts": 3,
    }}
    assert opener.open.call_count == 3 and sleep.call_count == 2


@pytest.mark.parametrize("interval,expected", [(10, 143), (25, 58), (50, 30)])
def test_long_route_geometry_with_sparse_progress(interval, expected):
    count = 18000
    meters = 2278200
    data = {"legs": [{"points": [
        {"latitude": 32 + 8 * i / count, "longitude": -96 - 16 * i / count}
        for i in range(count + 1)
    ]}], "progress": [
        {"pointIndex": 0, "distanceInMeters": 0, "travelTimeInSeconds": 0},
        {"pointIndex": count // 2, "distanceInMeters": meters // 2, "travelTimeInSeconds": 32000},
        {"pointIndex": count, "distanceInMeters": meters, "travelTimeInSeconds": 72000},
    ]}
    vertices = tomtom._vertices(data, meters, 72000)
    points = checkpoints(vertices, interval_mi=interval, departure=NOW)
    assert len(points) == expected
    assert points[-1].miles == pytest.approx(meters / 1609.344)
    assert (points[-1].eta - NOW).total_seconds() == 72000
    assert all(a.eta < b.eta for a, b in zip(points, points[1:]))
