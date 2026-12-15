from datetime import datetime, UTC
from math import inf, nan, nextafter

import pytest

from routing.risk import Risk, Weather, classify, rain_risk, snow_risk, wind_risk


@pytest.mark.parametrize("rule,thresholds,inclusive_last", [
    (lambda value: wind_risk(value, 0), (25, 35, 45, 55), False),
    (rain_risk, (.10, .25, .50, 1), True),
    (snow_risk, (.5, 1, 2, 3), True),
])
@pytest.mark.parametrize("index", range(4))
def test_boundaries(rule, thresholds, inclusive_last, index):
    boundary = thresholds[index]
    assert rule(nextafter(boundary, -inf)) == Risk(index)
    exact = index if inclusive_last and index == 3 else index + 1
    assert rule(boundary) == Risk(exact)
    assert rule(nextafter(boundary, inf)) == Risk(index + 1)


@pytest.mark.parametrize("wind,load,expected", [
    (0, 0, Risk.LOW),
    (25, 50000, Risk.MODERATE),
    (34.999, 50000, Risk.MODERATE),
    (35, 39999, Risk.HIGH),
    (35, 40000, Risk.HIGH),
    (35, 40000.01, Risk.SEVERE),
    (44.999, 40000, Risk.HIGH),
    (44.999, 40001, Risk.SEVERE),
    (45, 29999, Risk.SEVERE),
    (45, 30000, Risk.SEVERE),
    (45, 30000.01, Risk.NO_TRAVEL),
    (54.999, 30000, Risk.SEVERE),
    (54.999, 30001, Risk.NO_TRAVEL),
    (55, 0, Risk.NO_TRAVEL),
    (55, 50000, Risk.NO_TRAVEL),
])
def test_load(wind, load, expected):
    assert wind_risk(wind, load) == expected


@pytest.mark.parametrize("wind,rain,snow,load,expected", [
    (0, 0, 0, 0, Risk.LOW),
    (0, .10, 0, 100, Risk.MODERATE),
    (25, .25, .5, 0, Risk.HIGH),
    (0, .10, 3, 0, Risk.SEVERE),
    (35, .1, 1, 40001, Risk.SEVERE),
    (35, 1.01, 0, 0, Risk.NO_TRAVEL),
    (0, 0, 3.01, 0, Risk.NO_TRAVEL),
    (None, 0, 0, 0, None),
    (55, None, None, 0, Risk.NO_TRAVEL),
])
def test_overall(wind, rain, snow, load, expected):
    weather = Weather(valid_at=datetime(2026, 1, 1, tzinfo=UTC), wind_mph=wind,
                      rain_in_h=rain, snow_in_h=snow)
    assert classify(weather, load) == expected


@pytest.mark.parametrize("bad", [-1, nan, inf, -inf, True, "10 mph", None, 10**400])
@pytest.mark.parametrize("rule", [snow_risk, rain_risk, lambda x: wind_risk(x, 0),
                                   lambda x: classify(None, x)])
def test_invalid_values(rule, bad):
    with pytest.raises(ValueError):
        rule(bad)


def test_reject_other_unit_names():
    with pytest.raises(TypeError):
        Weather(valid_at=datetime.now(UTC), wind_kph=20, rain_in_h=0, snow_in_h=0)
