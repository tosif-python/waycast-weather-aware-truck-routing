import re
from datetime import UTC, datetime, timedelta

from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from providers import open_meteo, tomtom
from providers.http import ProviderError
from routing.geometry import checkpoints
from routing.recommendation import recommend, summarize
from routing.risk import Risk, hour_end
from routing.validation import number, utc


class PlanInput(serializers.Serializer):
    origin = serializers.CharField(max_length=250)
    destination = serializers.CharField(max_length=250)
    departure = serializers.CharField(max_length=40)
    load_lb = serializers.FloatField(min_value=0)
    interval_mi = serializers.ChoiceField(choices=(10, 25, 50))

    def validate(self, attrs):
        try:
            if set(self.initial_data) != set(self.fields):
                raise ValueError
            if any(not isinstance(self.initial_data[k], str) for k in ("origin", "destination")):
                raise ValueError
            number(self.initial_data["load_lb"], "cargo pounds")
            number(self.initial_data["interval_mi"], "interval miles")
            # fromisoformat silently truncates fractional digits beyond microseconds.
            if re.search(r"[.,]0*[1-9]", attrs["departure"]):
                raise ValueError
            departure = utc(datetime.fromisoformat(attrs["departure"]))
            if departure.microsecond or departure < self.context["now"] or departure.year >= 9999:
                raise ValueError
            attrs["departure"] = departure
        except (ValueError, OverflowError):
            raise serializers.ValidationError(
                "Use the five documented fields, numeric pounds and miles, and a future "
                "ISO departure with UTC offset and whole seconds."
            ) from None
        return attrs


def stamp(instant):
    return instant.isoformat().replace("+00:00", "Z")


def sample(weather):
    if weather is None:
        return None
    return {"forecast_time": stamp(weather.valid_at), "wind_mph": weather.wind_mph,
            "rain_in_h": weather.rain_in_h, "snow_in_h": weather.snow_in_h}


def location(point):
    return point.lat, point.lon


def explanation(decision):
    if decision.reason:
        return decision.reason
    if len(decision.ranked) == 1:
        return "Only eligible route."
    best, next_best = decision.ranked[:2]
    for risk in (Risk.SEVERE, Risk.HIGH):
        if best.miles[risk] < next_best.miles[risk]:
            return f"Fewer {risk.name} miles than {next_best.route_id}."
    if best.average_risk < next_best.average_risk:
        return f"Lower distance-weighted risk than {next_best.route_id}."
    if best.travel_seconds < next_best.travel_seconds:
        return f"Shorter travel time than {next_best.route_id}."
    return "Equal risk metrics and duration. Route ID resolved the tie."


def plan(origin, destination, departure, load_lb, interval_mi, now):
    start = tomtom.geocode(origin)
    end = tomtom.geocode(destination)
    if start == end:
        raise ProviderError("same_location", 422)
    paths = tomtom.routes(start, end, departure)
    groups = [checkpoints(path, interval_mi=interval_mi, departure=departure) for path in paths]
    anchor = now.replace(minute=0, second=0, microsecond=0)
    hours = [anchor + timedelta(hours=h) for h in range(49)]
    through = max(hours[-1], *(hour_end(group[-1].eta) for group in groups))
    series = open_meteo.forecasts((location(p) for group in groups for p in group), anchor, through)
    ids = {loc: i for i, loc in enumerate(series)}
    summaries, routes = [], []
    for i, (path, points) in enumerate(zip(paths, groups), start=1):
        weather = [series[location(p)].get(hour_end(p.eta)) for p in points]
        s = summarize(f"route-{i}", points, weather, load_lb=load_lb)
        summaries.append(s)
        routes.append({
            "id": s.route_id, "geometry": [location(v) for v in path],
            "distance_mi": points[-1].miles, "duration_seconds": s.travel_seconds,
            "eta": stamp(points[-1].eta),
            "checkpoints": [
                {"lat": p.lat, "lon": p.lon, "miles": p.miles, "eta": stamp(p.eta),
                 "slider_index": ids[location(p)], "weather": sample(w),
                 "risk": risk.name if risk is not None else None}
                for p, w, risk in zip(points, weather, s.risks)
            ],
            "summary": {"miles": {risk.name: mi for risk, mi in s.miles.items()},
                        "unknown_miles": s.unknown_miles, "average_risk": s.average_risk,
                        "complete": s.complete, "blocked": s.blocked, "eligible": s.eligible},
        })
    decision = recommend(summaries)
    return {
        "origin": location(start), "destination": location(end), "routes": routes,
        "recommendation": {
            "route_id": decision.best.route_id if decision.best else None,
            "ranking": [s.route_id for s in decision.ranked],
            "reason": explanation(decision),
        },
        "slider": {"anchor_utc": stamp(anchor), "hours": list(map(stamp, hours)),
                   "locations": [{"lat": lat, "lon": lon,
                                  "samples": [sample(values.get(h)) for h in hours]}
                                 for (lat, lon), values in series.items()]},
    }


@api_view(["POST"])
@parser_classes([JSONParser])
def route_plan(request):
    now = datetime.now(UTC)
    data = PlanInput(data=request.data, context={"now": now})
    data.is_valid(raise_exception=True)
    try:
        return Response(plan(**data.validated_data, now=now))
    except ProviderError as exc:
        payload = {"error": exc.code}
        if exc.diagnostic:
            payload["diagnostic"] = exc.diagnostic
        return Response(payload, status=exc.status)
    except (ValueError, OverflowError):
        return Response({"error": "invalid_route_geometry_or_time"}, status=502)
