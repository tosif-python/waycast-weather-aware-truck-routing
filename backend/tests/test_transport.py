"""Exercise the real urllib encoder over loopback with synthetic data only."""
import gzip
import json
import logging
import ssl
from http.client import IncompleteRead
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import MagicMock
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import pytest
from django.core.cache import cache

from providers import http, tomtom
from .test_providers import NOW, path

MARKER = "synthetic-only-+/&="


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    cache.clear()
    monkeypatch.setenv("TOMTOM_API_KEY", MARKER)
    monkeypatch.setattr(http.time, "sleep", lambda _: None)
    yield
    cache.clear()


def test_urllib_wire_parameters(monkeypatch, caplog):
    requests = []

    class LocalHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            parsed = urlsplit(self.path)
            requests.append((parsed.path, parse_qs(parsed.query)))
            if "geocode" in parsed.path:
                payload = {"results": [{"position": {"lat": 40, "lon": -74}}]}
            else:
                payload = {"routes": [path()]}
            body = gzip.compress(json.dumps(payload).encode())
            self.send_response(200)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), LocalHandler) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        worker.start()
        monkeypatch.setattr(tomtom, "BASE", f"http://127.0.0.1:{server.server_port}")
        try:
            with caplog.at_level(logging.INFO, logger="providers.http"):
                start = tomtom.geocode("private/City & 2")
                tomtom.routes(start, tomtom.Vertex(40.3, -74), NOW)
        finally:
            server.shutdown()
            worker.join()
    (geo, geo_args), (route, params) = requests
    assert geo == "/search/2/geocode/private%2FCity%20%26%202.json"
    assert geo_args == {"key": [MARKER], "limit": ["1"]}
    assert route == "/routing/1/calculateRoute/40,-74:40.3,-74/json"
    assert params == {
        "extendedRouteRepresentation": ["distance", "travelTime"],
        "travelMode": ["truck"], "maxAlternatives": ["2"],
        "departAt": ["2030-05-02T12:00:00Z"], "routeRepresentation": ["polyline"],
        "key": [MARKER],
    }
    assert "operation=routing" in caplog.text and "status=200" in caplog.text
    assert "private" not in caplog.text and "synthetic-only" not in caplog.text


@pytest.mark.parametrize("error,category", [
    (URLError(ssl.SSLCertVerificationError(1, MARKER)), "SSLCertVerificationError"),
    (URLError(ConnectionResetError(10054, MARKER)), "ConnectionResetError"),
    (URLError(PermissionError(13, MARKER)), "PermissionError"),
    (HTTPError(MARKER, 503, MARKER, {}, None), "HTTPError"),
    (TimeoutError(MARKER), "TimeoutError"),
])
def test_redacted_diagnostics(monkeypatch, caplog, error, category):
    opener = MagicMock()
    monkeypatch.setattr(http, "build_opener", lambda *_: opener)
    opener.open.side_effect = error
    with pytest.raises(http.ProviderError) as exc:
        tomtom.geocode("private address")
    assert f"category={category}" in caplog.text
    assert "operation=geocoding" in caplog.text
    if category == "HTTPError":
        assert "status=503" in caplog.text
    for text in (str(exc.value), caplog.text):
        assert all(s not in text for s in ("synthetic-only", "private", "https://", "key="))


def test_interrupted_body_retries(monkeypatch, caplog):
    opener = MagicMock()
    monkeypatch.setattr(http, "build_opener", lambda *_: opener)
    reply = opener.open.return_value.__enter__.return_value
    reply.status = 200
    reply.read.side_effect = [IncompleteRead(MARKER.encode()), b'{"results":[{"position":{"lat":1,"lon":2}}]}']
    assert tomtom.geocode("private address").lat == 1
    assert "stage=body status=200 category=IncompleteRead" in caplog.text
    assert MARKER not in caplog.text


def test_short_identity_body_retried_before_decoding(monkeypatch, caplog):
    opener = MagicMock()
    monkeypatch.setattr(http, "build_opener", lambda *_: opener)
    reply = opener.open.return_value.__enter__.return_value
    reply.status = 200
    body = json.dumps({"routes": [path()]}).encode()
    reply.getheader.side_effect = {"Content-Length": str(len(body))}.get
    reply.read.side_effect = [body[:120], body]
    assert len(tomtom.routes(tomtom.Vertex(40, -74), tomtom.Vertex(40.3, -74), NOW)) == 1
    assert "category=IncompleteRead" in caplog.text
    assert opener.open.call_count == 2
    assert opener.open.call_args.kwargs["timeout"] == 30
    assert opener.open.call_args.args[0].get_header("Accept-encoding") == "gzip"


@pytest.mark.parametrize("compressed", [True, False])
def test_bound_wire_and_expanded_response(monkeypatch, compressed, caplog):
    monkeypatch.setattr(http, "MAX_BYTES", 100)
    opener = MagicMock()
    monkeypatch.setattr(http, "build_opener", lambda *_: opener)
    reply = opener.open.return_value.__enter__.return_value
    reply.status = 200
    payload = b"x" * 150
    reply.read.return_value = gzip.compress(payload) if compressed else payload
    reply.getheader.side_effect = {"Content-Encoding": "gzip" if compressed else "identity"}.get
    with pytest.raises(http.ProviderError, match="tomtom_oversized"):
        tomtom.geocode("private address")
    assert "category=oversized" in caplog.text and opener.open.call_count == 1
