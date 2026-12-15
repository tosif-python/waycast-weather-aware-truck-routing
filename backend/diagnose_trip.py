"""One isolated, cold Dallas–Salt Lake City POST using the on-disk Django code."""
import os
import sys
import warnings
from datetime import UTC, datetime, timedelta
from getpass import GetPassWarning, getpass

import django
from django.test import Client


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()
    if not os.getenv("TOMTOM_API_KEY", "").strip():
        if not sys.stdin.isatty():
            raise SystemExit("Use an interactive terminal for the hidden prompt.")
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            os.environ["TOMTOM_API_KEY"] = getpass("TomTom key (hidden): ").strip()
        if not os.environ["TOMTOM_API_KEY"]:
            raise SystemExit("No key entered. No request sent.")

    departure = (datetime.now(UTC) + timedelta(hours=2)).replace(microsecond=0).isoformat()
    trip = dict(origin="Dallas, Texas, USA", destination="Salt Lake City, Utah, USA",
                departure=departure, load_lb=32000, interval_mi=25)
    client = Client(raise_request_exception=False, HTTP_HOST="127.0.0.1")
    response = client.post("/api/routes/plan/", trip, content_type="application/json")
    print("In-process Django HTTP", response.status_code)
    if not response.headers.get("Content-Type", "").startswith("application/json"):
        return 1
    data = response.json()
    if response.status_code != 200:
        print("Error", data.get("error"), "Diagnostic", data.get("diagnostic"))
        return 1
    for route in data["routes"]:
        print(route["id"], round(route["distance_mi"], 2), "mi",
              len(route["checkpoints"]), "checkpoints, complete:", route["summary"]["complete"])
    print("Forecast locations:", len(data["slider"]["locations"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
