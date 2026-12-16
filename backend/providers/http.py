import gzip
import hashlib
import io
import json
import logging
import socket
import ssl
import time
import zlib
from functools import wraps
from http.client import HTTPException, IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.core.cache import cache

from config.security import Window

log = logging.getLogger("providers.http")
MAX_BYTES = 8_000_000
_budgets = {"tomtom": Window(), "open_meteo": Window()}


def _operation(url):
    if "/calculateRoute/" in url:
        return "routing"
    if "/geocode/" in url:
        return "geocoding"
    return "forecast"


def _diagnose(operation, attempt, started, stage, status, category, errno=None):
    # Only fixed labels and numbers. Exception text may contain credentials.
    log.log(logging.INFO if category == "ok" else logging.WARNING,
            "operation=%s attempt=%d stage=%s status=%s category=%s errno=%s elapsed_ms=%d",
            operation, attempt + 1, stage, status, category, errno,
            (time.monotonic() - started) * 1000)


class ProviderError(Exception):
    def __init__(self, code, status=502, *, diagnostic=None):
        super().__init__(code)
        self.code = code
        self.status = status
        self.diagnostic = diagnostic


def _failure(provider, operation, stage, status, cause, attempt):
    # Public diagnostics use fixed names only. Never forward exception text,
    # request objects, provider bodies, proxy details or response headers.
    categories = (
        (HTTPError, "http_error"),
        (ssl.SSLCertVerificationError, "certificate_error"),
        (ssl.SSLEOFError, "tls_interrupted"),
        (ssl.SSLError, "tls_error"),
        (PermissionError, "permission_denied"),
        (socket.gaierror, "dns_error"),
        (TimeoutError, "timeout"),
        (IncompleteRead, "incomplete_read"),
        (ConnectionResetError, "connection_reset"),
        (ConnectionError, "connection_error"),
        (HTTPException, "http_protocol_error"),
        ((gzip.BadGzipFile, EOFError, zlib.error), "compressed_body_error"),
    )
    category = next((label for cls, label in categories if isinstance(cause, cls)), "transport_error")
    detail = {"operation": operation, "stage": stage, "category": category,
              "upstream_status": status if type(status) is int else None, "attempts": attempt + 1}
    if category == "timeout":
        return ProviderError(provider + "_timeout", 504, diagnostic=detail)
    return ProviderError(provider + "_unavailable", diagnostic=detail)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _read_body(response):
    """A bounded HTTPResponse.read can return a short body without raising."""
    length = response.getheader("Content-Length")
    expected = int(length) if isinstance(length, str) and length.isdecimal() else None
    if response.getheader("Transfer-Encoding") == "chunked":
        expected = None
    if expected is not None and expected > MAX_BYTES:
        raise OverflowError
    raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise OverflowError
    if expected is not None and len(raw) < expected:
        raise IncompleteRead(raw, expected - len(raw))
    encoding = response.getheader("Content-Encoding")
    if isinstance(encoding, str) and encoding.lower() == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise OverflowError
    return raw


def checked(provider):
    """Keep raw provider data and exception text out of HTTP responses."""
    def decorate(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError, ArithmeticError):
                log.warning("operation=%s stage=adapter category=invalid_payload", fn.__name__)
                raise ProviderError(provider + "_malformed") from None
        return wrapper
    return decorate


def get_json(provider, url, params, ttl):
    operation = _operation(url)
    target = url + "?" + urlencode(params, doseq=True)
    digest = hashlib.sha256(target.encode()).hexdigest()
    saved = cache.get(digest)
    if saved is not None:
        return saved
    # A third routing attempt can recover from two successive interruptions.
    # Keep the exact truck, departure and alternative parameters on every try.
    delays = (1, 3) if operation == "routing" else (.25,)
    for attempt in range(len(delays) + 1):
        limits = getattr(settings, "PROVIDER_LIMITS", {}).get(provider)
        if limits and not _budgets[provider].admit(*limits):
            raise ProviderError(provider + "_rate_limited", 429)
        started = time.monotonic()
        stage, status = "connect_or_headers", None
        try:
            request = Request(target, headers={"Accept": "application/json",
                                               "Accept-Encoding": "gzip"})
            timeout = 30 if operation == "routing" else 6
            with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
                stage, status = "body", response.status
                raw = _read_body(response)
            stage = "json"
            data = json.loads(raw)
            if not isinstance(data, (list, dict)):
                raise ValueError
            cache.set(digest, data, ttl)
            _diagnose(operation, attempt, started, stage, status, "ok")
            return data
        except HTTPError as exc:
            _diagnose(operation, attempt, started, stage, exc.code, "HTTPError")
            exc.close()
            if exc.code == 429:
                raise ProviderError(provider + "_rate_limited", 429) from None
            if exc.code in (401, 403):
                raise ProviderError(provider + "_access_denied", 503) from None
            if exc.code not in (500, 502, 503, 504):
                raise ProviderError(provider + "_rejected") from None
            error = _failure(provider, operation, stage, exc.code, exc, attempt)
        except OverflowError:
            _diagnose(operation, attempt, started, stage, status, "oversized")
            raise ProviderError(provider + "_oversized") from None
        except (URLError, OSError, HTTPException, EOFError, zlib.error) as exc:
            cause = getattr(exc, "reason", exc)
            _diagnose(operation, attempt, started, stage, status, type(cause).__name__,
                      getattr(cause, "winerror", None) or getattr(cause, "errno", None))
            error = _failure(provider, operation, stage, status, cause, attempt)
            if isinstance(cause, (ssl.SSLCertVerificationError, PermissionError)):
                raise error from None
        except (ValueError, RecursionError):
            _diagnose(operation, attempt, started, stage, status, "invalid_json")
            raise ProviderError(provider + "_malformed") from None
        if attempt == len(delays):
            raise error from None
        time.sleep(delays[attempt])
