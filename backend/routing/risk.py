from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import IntEnum

from .validation import number, utc


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


def wind_risk(mph, load_lb):
    wind = number(mph, "wind mph")
    load = number(load_lb, "load lb")
    if wind >= 55 or (wind >= 45 and load > 30_000):
        return Risk.NO_TRAVEL
    if wind >= 45 or (wind >= 35 and load > 40_000):
        return Risk.SEVERE
    if wind >= 35:
        return Risk.HIGH
    return Risk.MODERATE if wind >= 25 else Risk.LOW


def _precipitation(rate, moderate, high, severe, maximum):
    if rate > maximum:
        return Risk.NO_TRAVEL
    if rate >= severe:
        return Risk.SEVERE
    if rate >= high:
        return Risk.HIGH
    return Risk.MODERATE if rate >= moderate else Risk.LOW


def rain_risk(inches_per_hour):
    return _precipitation(number(inches_per_hour, "rain in/h"), .10, .25, .50, 1.00)


def snow_risk(inches_per_hour):
    return _precipitation(number(inches_per_hour, "snow in/h"), .5, 1, 2, 3)


def hour_end(instant):
    instant = utc(instant)
    hour = instant.replace(minute=0, second=0, microsecond=0)
    return hour if instant == hour else hour + timedelta(hours=1)


@dataclass(frozen=True, kw_only=True)
class Weather:
    valid_at: datetime
    wind_mph: float | None
    rain_in_h: float | None
    snow_in_h: float | None
    hourly: bool = False

    def matches(self, eta):
        return utc(self.valid_at) == (hour_end(eta) if self.hourly else utc(eta))

    def __post_init__(self):
        utc(self.valid_at)
        for name in ("wind_mph", "rain_in_h", "snow_in_h"):
            value = getattr(self, name)
            if value is not None:
                number(value, name)


def classify(weather: Weather | None, load_lb: float) -> Risk | None:
    """None denotes unknown. A known prohibition still holds with missing fields."""
    number(load_lb, "load lb")
    if weather is None:
        return None
    if not isinstance(weather, Weather):
        raise ValueError("Expected Weather or None")
    risks = (
        wind_risk(weather.wind_mph, load_lb) if weather.wind_mph is not None else None,
        rain_risk(weather.rain_in_h) if weather.rain_in_h is not None else None,
        snow_risk(weather.snow_in_h) if weather.snow_in_h is not None else None,
    )
    if Risk.NO_TRAVEL in risks:
        return Risk.NO_TRAVEL
    return None if None in risks else max(risks)
