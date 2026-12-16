import logging
from collections import deque
from threading import Lock
from time import monotonic

from django.http import JsonResponse


class EventFormatter(logging.Formatter):
    def format(self, record):
        status = getattr(record, "status_code", None)
        return f"{record.levelname} application event status={status if type(status) is int else '-'}"


class Window:
    """Rolling, thread-safe limits for one small, single-worker deployment."""

    def __init__(self):
        self.events = deque()
        self.lock = Lock()

    def admit(self, minute, day):
        with self.lock:
            now = monotonic()
            while self.events and self.events[0] <= now - 86400:
                self.events.popleft()
            if len(self.events) >= day or (
                    len(self.events) >= minute and self.events[-minute] > now - 60):
                return False
            self.events.append(now)
            return True


class HostCheck:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.get_host()  # Validate even when WhiteNoise would short-circuit Django.
        return self.get_response(request)


class PlanningGuard:
    def __init__(self, get_response):
        self.get_response = get_response
        self.plans = Window()

    def __call__(self, request):
        if request.method == "POST" and request.path_info == "/api/routes/plan/":
            # Anonymous JSON only. Reject foreign browser origins while preserving
            # non-browser API clients that send no Origin or Fetch Metadata.
            origin = request.headers.get("Origin")
            site = request.headers.get("Sec-Fetch-Site")
            if (origin is not None and origin != f"{request.scheme}://{request.get_host()}") or (
                    site is not None and site not in ("same-origin", "none")):
                return JsonResponse({"error": "origin_denied"}, status=403)
            if not self.plans.admit(6, 100):
                return JsonResponse({"error": "planning_rate_limited"}, status=429)
        return self.get_response(request)
