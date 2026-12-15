from datetime import datetime, timezone
from math import isfinite


def number(value, name, minimum=0, maximum=float("inf")):
    if type(value) in (int, float) and minimum <= value <= maximum:
        try:
            if isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise ValueError(f"Invalid {name}: expected a finite number in [{minimum}, {maximum}]")


def utc(value):
    if isinstance(value, datetime):
        try:
            if value.utcoffset() is not None:
                return value.astimezone(timezone.utc)
        except (OverflowError, ValueError):
            pass
    raise ValueError("Expected a timezone-aware timestamp representable in UTC")
