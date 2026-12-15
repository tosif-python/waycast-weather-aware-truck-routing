from datetime import UTC, datetime, timedelta, timezone
from math import inf, nan

import pytest

from routing.geometry import Vertex, checkpoints

START = datetime(2026, 1, 1, 1, tzinfo=timezone(timedelta(hours=2)))


def sample(vertices, interval=10, departure=START, duration=600):
    return checkpoints(vertices, interval_mi=interval, departure=departure, total_seconds=duration)


@pytest.mark.parametrize("interval,expected", [
    (10, [0, 10, 20, 30, 40, 50, 60]), (25, [0, 25, 50, 60]), (50, [0, 50, 60]),
])
def test_intervals_and_proportional_time(interval, expected):
    points = sample([Vertex(0, 0, 0), Vertex(0, 1, 60)], interval)
    assert [p.miles for p in points] == expected
    for point in points:
        assert point.eta == START + timedelta(seconds=point.miles * 10)
        assert point.eta.tzinfo is UTC
        assert point.lon == pytest.approx(point.miles / 60)


def test_turn_and_sparse_cumulative_times():
    points = sample([Vertex(0, 0, 0), Vertex(0, .1, 10), Vertex(0, .2, 20, 500),
                     Vertex(.2, .2, 40, 600)], duration=None)
    assert [(p.eta - START).total_seconds() for p in points] == [0, 250, 500, 550, 600]
    assert points[2].lat == 0
    assert points[3].lat == pytest.approx(.1)
    assert points[3].lon == pytest.approx(.2)


def test_measure_polyline_not_chord():
    points = sample([Vertex(0, 0), Vertex(0, 1), Vertex(1, 1)])
    assert points[-1].miles == pytest.approx(138.187, abs=.002)
    assert points[8].lon == pytest.approx(1)
    assert points[8].lat > 0


def test_antimeridian():
    points = sample([Vertex(0, 179.9, 0), Vertex(0, -179.9, 20)])
    assert abs(points[1].lon) == pytest.approx(180)


def test_short_route():
    points = sample([Vertex(1, 2), Vertex(1, 2.01)])
    assert len(points) == 2
    assert points[-1].eta == START + timedelta(seconds=600)


@pytest.mark.parametrize("vertices", [
    [], None, [Vertex(0, 0)], [1, 2], [Vertex(0, 0), Vertex(0, 0)],
    [Vertex(0, 0), Vertex(0, 180)], [Vertex(0, 0, 0), Vertex(0, 1)],
    [Vertex(0, 0, 1), Vertex(0, 1, 10)], [Vertex(0, 0, 0), Vertex(0, 1, 0)],
    [Vertex(0, 0, seconds=1), Vertex(0, 1)],
    [Vertex(0, 0), Vertex(0, 1, seconds=700), Vertex(1, 1)],
    [Vertex(0, 0), Vertex(0, 1, seconds=500)],
])
def test_invalid_geometry(vertices):
    with pytest.raises(ValueError):
        sample(vertices)


@pytest.mark.parametrize("args", [(91, 0), (-91, 0), (0, 181), (0, -181), (nan, 0),
                                  (0, inf), (0, 1, -1), (0, 1, 0, -1)])
def test_invalid_vertex(args):
    with pytest.raises(ValueError):
        Vertex(*args)


@pytest.mark.parametrize("kwargs", [
    {"interval": x} for x in (0, 15, "10", True, nan, inf)
] + [{"duration": x} for x in (0, -1, nan, inf, None, 1e30)]
  + [{"departure": x} for x in (None, "now", datetime(2026, 1, 1), datetime.max.replace(tzinfo=UTC))])
def test_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        sample([Vertex(0, 0), Vertex(0, 1)], **kwargs)
