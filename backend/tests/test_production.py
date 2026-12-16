import logging
import runpy
import secrets

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import Client

from config import security
from providers import http


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", secrets.token_urlsafe(54))
    monkeypatch.setenv("TOMTOM_API_KEY", secrets.token_hex())
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "example.test")
    monkeypatch.setenv("DJANGO_TRUST_PROXY", "1")


@pytest.mark.parametrize("name,value", [
    ("DJANGO_SECRET_KEY", ""), ("DJANGO_SECRET_KEY", "weak"),
    ("TOMTOM_API_KEY", " "), ("DJANGO_ALLOWED_HOSTS", ""),
    ("DJANGO_ALLOWED_HOSTS", "*"), ("DJANGO_ALLOWED_HOSTS", ".example.test"),
    ("DJANGO_ALLOWED_HOSTS", "https://example.test"),
])
def test_require_configuration(env, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ImproperlyConfigured):
        runpy.run_module("config.production")


@pytest.fixture
def browser(env, settings):
    config = runpy.run_module("config.production")
    for name in ("ALLOWED_HOSTS", "SECURE_PROXY_SSL_HEADER", "SECURE_SSL_REDIRECT",
                 "SECURE_REFERRER_POLICY", "SECURE_HSTS_SECONDS", "ROOT_URLCONF"):
        setattr(settings, name, config[name])
    # Static assets are covered separately by smoke_production.py after npm build.
    settings.MIDDLEWARE = [m for m in config["MIDDLEWARE"] if not m.startswith("whitenoise.")]
    return Client(HTTP_HOST="example.test", enforce_csrf_checks=True)


def test_proxy_and_host(browser):
    assert browser.get("/api/health/").status_code == 301
    assert browser.get("/", HTTP_HOST="foreign.test").status_code == 400
    response = browser.get("/api/health/", HTTP_X_FORWARDED_PROTO="https")
    assert response.json() == {"status": "ok"}
    assert response["X-Frame-Options"] == "DENY"
    assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response["Strict-Transport-Security"] == "max-age=3600"


def test_no_implicit_proxy(env, monkeypatch):
    monkeypatch.delenv("DJANGO_TRUST_PROXY")
    assert "SECURE_PROXY_SSL_HEADER" not in runpy.run_module("config.production")


def test_railway_probe_and_public_proxy(browser, settings, monkeypatch):
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "example.up.railway.app,healthcheck.railway.app")
    config = runpy.run_module("config.production")
    settings.ALLOWED_HOSTS = config["ALLOWED_HOSTS"]
    settings.SECURE_REDIRECT_EXEMPT = config["SECURE_REDIRECT_EXEMPT"]
    probe = browser.get("/api/health/", HTTP_HOST="healthcheck.railway.app")
    assert probe.status_code == 200 and probe.json() == {"status": "ok"}
    public = {"HTTP_HOST": "example.up.railway.app"}
    assert browser.get("/api/routes/plan/", **public).status_code == 301
    assert browser.get("/api/health/", HTTP_HOST="other.up.railway.app").status_code == 400
    assert browser.get("/api/health/", HTTP_X_FORWARDED_PROTO="https", **public).status_code == 200


def test_dynamic_port(monkeypatch):
    from pathlib import Path
    monkeypatch.setenv("PORT", "43219")
    config = runpy.run_path(str(Path(__file__).resolve().parents[1] / "gunicorn.conf.py"))
    assert config["bind"] == "0.0.0.0:43219"


def test_browser_and_quota(browser):
    def post(**headers):
        return browser.post("/api/routes/plan/", {}, secure=True,
                            content_type="application/json", **headers).status_code
    assert post(HTTP_ORIGIN="https://foreign.test") == 403
    assert post(HTTP_SEC_FETCH_SITE="cross-site") == 403
    assert post(HTTP_ORIGIN="https://example.test") == 400
    assert [post() for _ in range(5)] == [400] * 5
    assert post() == 429
    assert browser.get("/api/health/", secure=True).status_code == 200


def test_rolling_limits(monkeypatch):
    window = security.Window()
    for now, expected in [(0, True), (59, False), (60, True), (120, False), (86400, True)]:
        monkeypatch.setattr(security, "monotonic", lambda: now)
        assert window.admit(1, 2) == expected


def test_budget_stops_retry(monkeypatch, settings):
    settings.PROVIDER_LIMITS = {"tomtom": (1, 2)}
    monkeypatch.setitem(http._budgets, "tomtom", security.Window())
    monkeypatch.setattr(http.time, "sleep", lambda _: None)
    calls = []
    def offline(*args):
        calls.append(True)
        raise TimeoutError
    monkeypatch.setattr(http, "build_opener", offline)
    with pytest.raises(http.ProviderError) as error:
        http.get_json("tomtom", "https://example.test/geocode/", {}, 60)
    assert error.value.status == 429 and len(calls) == 1


def test_log_metadata_only():
    record = logging.makeLogRecord({"msg": "sensitive", "levelname": "ERROR"})
    assert "sensitive" not in security.EventFormatter().format(record)
