"""Production only. Local manage.py and pytest still default to config.settings."""
import re

from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F403


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing production setting: {name}")
    return value


def production_hosts(value):
    hosts = [host.strip().lower() for host in value.split(",")]
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if any(len(host) > 253 or not re.fullmatch(rf"{label}(?:\.{label})*", host)
           for host in hosts):
        raise ImproperlyConfigured("Use explicit hostnames without schemes, wildcards or ports")
    return hosts


SECRET_KEY = required("DJANGO_SECRET_KEY")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("Use a strong production DJANGO_SECRET_KEY of at least 50 characters")
required("TOMTOM_API_KEY")
ALLOWED_HOSTS = production_hosts(required("DJANGO_ALLOWED_HOSTS"))
WSGI_APPLICATION = "config.wsgi.application"
ROOT_URLCONF = "config.production_urls"

MIDDLEWARE = [
    "config.security.HostCheck",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "config.security.PlanningGuard",
]
SECURE_SSL_REDIRECT = True
if "healthcheck.railway.app" in ALLOWED_HOSTS:
    # Railway probes the container directly and requires 200 instead of a redirect.
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]
# Enable only behind a TLS terminator which replaces client-supplied protocol headers.
if os.environ.get("DJANGO_TRUST_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 3600
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
STATIC_ROOT = FRONTEND_DIST / "assets"
STATIC_URL = "/assets/"
WHITENOISE_USE_FINDERS = False
WHITENOISE_AUTOREFRESH = False
PROVIDER_LIMITS = {"tomtom": (20, 200), "open_meteo": (40, 500)}

# Keep only the fixed provider diagnostics. Django exception messages may
# contain a request URL or user input, so emit event metadata only.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"event": {"()": "config.security.EventFormatter"}},
    "handlers": {
        "event": {"class": "logging.StreamHandler", "formatter": "event"},
        "provider": {"class": "logging.StreamHandler"},
    },
    "loggers": {
        "django": {"handlers": ["event"], "level": "WARNING", "propagate": False},
        "django.server": {"handlers": ["event"], "level": "WARNING", "propagate": False},
        "providers.http": {"handlers": ["provider"], "level": "INFO", "propagate": False},
    },
    "root": {"handlers": ["event"], "level": "WARNING"},
}
