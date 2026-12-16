"""Exercise the built dashboard through the production WSGI stack without provider traffic."""
import re
import sys

from django.conf import settings
from django.test import Client


def check():
    from config.wsgi import application  # noqa: F401 - boot the real middleware

    if settings.ROOT_URLCONF != "config.production_urls":
        raise RuntimeError("Expected production settings")
    client = Client(HTTP_HOST=settings.ALLOWED_HOSTS[0], enforce_csrf_checks=True)
    page = client.get("/", secure=True)
    assert page.status_code == 200
    html = b"".join(page.streaming_content).decode()
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
    assert any(a.endswith(".js") for a in assets) and any(a.endswith(".css") for a in assets)
    for url in assets:
        response = client.get(url, secure=True)
        assert response.status_code == 200 and response["Content-Type"] != "text/html"
        assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
        response.close()
    notices = client.get("/assets/third-party-notices.txt", secure=True)
    assert notices.status_code == 200 and notices["Content-Type"].startswith("text/plain")
    body = b"".join(notices.streaming_content)
    assert b"react-leaflet 5.0.0" in body and b"@react-leaflet/core 3.0.0" in body
    assert body.count(b"Hippocratic License Version Number: 2.1") == 2
    assert client.get("/api/health/", secure=True).json() == {"status": "ok"}
    assert client.get("/api/missing/", secure=True).status_code == 404
    assert client.post("/api/routes/plan/", {}, content_type="application/json", secure=True,
                       HTTP_ORIGIN="https://" + settings.ALLOWED_HOSTS[0]).status_code == 400
    print(f"Production WSGI, dashboard, {len(assets)} asset references, health and invalid POST passed")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run the smoke check without Python optimization")
    check()
