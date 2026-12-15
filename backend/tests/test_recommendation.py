"""Synthetic routes and forecasts for domain tests only."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import permutations
from math import nan

import pytest

from routing.geometry import Vertex, checkpoints
from routing.recommendation import recommend, summarize
from routing.risk import Risk, Weather

START = datetime(2026, 2, 1, tzinfo=UTC)


def route_data(distance, seconds=600):
    return checkpoints([Vertex(0, 0, 0), Vertex(0, .2, distance)], interval_mi=10,
                       departure=START, total_seconds=seconds)


def forecast(point, wind):
    return Weather(valid_at=point.eta, wind_mph=wind, rain_in_h=0, snow_in_h=0)


def route(name, winds, distance=25, seconds=600, load=0):
    points = route_data(distance, seconds)
    data = [forecast(p, w) if w is not None else None for p, w in zip(points, winds, strict=True)]
    return summarize(name, points, data, load_lb=load)


def test_weighted_segments_and_remainder():
    result = route("A", [0, 25, 0, 35, 45, 55], 43.5)
    assert result.miles == {Risk.LOW: 0, Risk.MODERATE: 20, Risk.HIGH: 10,
                            Risk.SEVERE: 10, Risk.NO_TRAVEL: 3.5}
    assert sum(result.miles.values()) == 43.5
    assert result.average_risk == pytest.approx((20 + 20 + 30 + 14) / 43.5)
    assert result.travel_seconds == 600
    assert result.blocked


def test_interior_peak_counts_both_sides_once():
    result = route("A", [0, 35, 0, 0], load=40001)
    assert result.miles[Risk.SEVERE] == 20
    assert result.miles[Risk.LOW] == 5
    assert result.average_risk == 2.4


@pytest.mark.parametrize("index,unknown", [(0, 10), (1, 20), (2, 15), (3, 5)])
def test_missing_forecast(index, unknown):
    winds = [0] * 4
    winds[index] = None
    result = route("A", winds)
    assert not result.complete and not result.eligible
    assert result.average_risk is None
    assert result.unknown_miles == unknown
    assert result.miles[Risk.LOW] + unknown == 25
    assert recommend([result]).best is None


@pytest.mark.parametrize("field", ["wind_mph", "rain_in_h", "snow_in_h", "valid_at"])
def test_incomplete_or_stale(field):
    points = route_data(7)
    data = [forecast(p, 0) for p in points]
    data[1] = replace(data[1], **{field: START if field == "valid_at" else None})
    result = summarize("A", points, data, load_lb=0)
    assert not result.eligible
    assert result.unknown_miles == 7


def test_partial_weather_preserves_known_block():
    points = route_data(5)
    result = summarize("A", points, [None, replace(forecast(points[1], 45), snow_in_h=None)],
                       load_lb=30001)
    assert result.blocked and not result.complete
    assert result.miles[Risk.NO_TRAVEL] == 5
    assert result.unknown_miles == 0
    assert result.average_risk is None


def test_exclusions_and_no_recommendation():
    blocked = route("blocked", [55, 0, 0, 0])
    unknown = route("unknown", [0, None, 0, 0])
    eligible = route("eligible", [45, 45, 45, 45])
    for candidates in ([], [blocked], [unknown, blocked]):
        result = recommend(candidates)
        assert result.best is None and result.reason and not result.ranked
    result = recommend([unknown, eligible, blocked])
    assert result.best == eligible and result.ranked == (eligible,)
    assert result.reason is None


@pytest.mark.parametrize("better,worse", [
    ([35, 35, 35, 35], [0, 0, 0, 45]),  # fewer Severe miles despite higher average
    ([25, 25, 25, 25], [0, 0, 0, 35]),  # fewer High miles despite higher average
    ([0, 0, 0, 25], [25, 0, 0, 0]),  # weighted average
])
def test_priority_before_time_and_id(better, worse):
    first = route("Z", better, seconds=900)
    second = route("A", worse, seconds=300)
    assert recommend([second, first]).best == first


def test_time_then_stable_id_across_input_permutations():
    routes = [route(name, [0] * 4, seconds=duration)
              for name, duration in [("A", 500), ("C", 400), ("B", 400)]]
    for order in permutations(routes):
        assert [r.route_id for r in recommend(order).ranked] == ["B", "C", "A"]


def test_duplicate_ids():
    a = route("A", [0] * 4)
    with pytest.raises(ValueError):
        recommend([a, a])


@pytest.mark.parametrize("data", [None, [], [None], [None] * 3, [None, 0]])
def test_malformed_weather_sequence(data):
    with pytest.raises(ValueError):
        summarize("A", route_data(5), data, load_lb=0)


def test_invalid_inputs():
    a, b = route_data(5)
    for points in ([], [a], [b, a], [a, a], [a, replace(b, eta=START - timedelta(seconds=1))]):
        with pytest.raises(ValueError):
            summarize("A", points, [None] * len(points), load_lb=0)
    with pytest.raises(ValueError):
        summarize(" ", [a, b], [None, None], load_lb=0)
    with pytest.raises(ValueError):
        summarize("A", [a, b], [None, None], load_lb=nan)
    with pytest.raises(ValueError):
        replace(forecast(a, 0), valid_at=START.replace(tzinfo=None))
