from collections.abc import Mapping
from dataclasses import dataclass
from itertools import pairwise
from math import fsum
from types import MappingProxyType

from .geometry import Checkpoint
from .risk import Risk, Weather, classify
from .validation import number, utc


@dataclass(frozen=True)
class RouteSummary:
    route_id: str
    risks: tuple[Risk | None, ...]
    miles: Mapping[Risk, float]
    unknown_miles: float
    average_risk: float | None
    travel_seconds: float
    complete: bool

    @property
    def blocked(self):
        return Risk.NO_TRAVEL in self.risks

    @property
    def eligible(self):
        return self.complete and not self.blocked


def summarize(route_id, points, forecasts, *, load_lb):
    """Forecasts follow checkpoint order. Use None for missing observations."""
    if not isinstance(route_id, str) or not route_id.strip():
        raise ValueError("Route ID required")
    number(load_lb, "load lb")
    if (not isinstance(points, (tuple, list)) or len(points) < 2
            or not all(isinstance(p, Checkpoint) for p in points)):
        raise ValueError("Expected at least two checkpoints")
    if points[0].miles != 0 or any(a.miles >= b.miles or utc(a.eta) > utc(b.eta)
                                  for a, b in pairwise(points)):
        raise ValueError("Invalid checkpoint order or starting distance")
    duration = (utc(points[-1].eta) - utc(points[0].eta)).total_seconds()
    if duration <= 0:
        raise ValueError("Positive travel duration required")
    if not isinstance(forecasts, (tuple, list)) or len(forecasts) != len(points):
        raise ValueError("Supply one forecast or explicit None per checkpoint")

    risks = []
    complete = True
    for point, weather in zip(points, forecasts):
        if weather is not None and not isinstance(weather, Weather):
            raise ValueError("Invalid forecast")
        if weather is None or not weather.matches(point.eta):
            weather = None
        if weather is None or None in (weather.wind_mph, weather.rain_in_h, weather.snow_in_h):
            complete = False
        risks.append(classify(weather, load_lb))

    lengths = {risk: [] for risk in Risk}
    unknown = []
    for (a, b), (left, right) in zip(pairwise(points), pairwise(risks)):
        distance = b.miles - a.miles
        if Risk.NO_TRAVEL in (left, right):
            lengths[Risk.NO_TRAVEL].append(distance)
        elif None in (left, right):
            unknown.append(distance)
        else:
            lengths[max(left, right)].append(distance)

    miles = {risk: fsum(parts) for risk, parts in lengths.items()}
    average = None
    if complete:
        average = fsum(risk * distance for risk, distance in miles.items()) / points[-1].miles
    return RouteSummary(route_id, tuple(risks), MappingProxyType(miles), fsum(unknown),
                        average, duration, complete)


@dataclass(frozen=True)
class Recommendation:
    ranked: tuple[RouteSummary, ...]
    reason: str | None

    @property
    def best(self):
        return self.ranked[0] if self.ranked else None


def recommend(routes):
    if not isinstance(routes, (list, tuple)) or not all(isinstance(r, RouteSummary) for r in routes):
        raise ValueError("Expected route summaries")
    if len({r.route_id for r in routes}) != len(routes):
        raise ValueError("Route IDs must be unique")
    ranked = sorted(
        (r for r in routes if r.eligible),
        key=lambda r: (r.miles[Risk.SEVERE], r.miles[Risk.HIGH],
                       r.average_risk, r.travel_seconds, r.route_id),
    )
    if not ranked:
        return Recommendation((), "No recommendation. No routes supplied or all routes are blocked or missing weather.")
    return Recommendation(tuple(ranked), None)
