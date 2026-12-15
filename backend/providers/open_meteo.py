from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import batched

from routing.risk import Weather
from routing.validation import number
from .http import checked, get_json

URL = "https://api.open-meteo.com/v1/forecast"
UNITS = {"wind_speed_10m": "km/h", "rain": "mm", "showers": "mm", "snowfall": "cm"}


def _convert(divisor, *values):
    if None in values:
        return None
    return float(sum(Decimal(str(v)) for v in values) / Decimal(divisor))


def _series(payload):
    if payload["utc_offset_seconds"] != 0:
        raise ValueError
    hourly = payload["hourly"]
    times = hourly["time"]
    if not isinstance(times, list):
        raise ValueError
    for name, unit in UNITS.items():
        if payload["hourly_units"][name] != unit:
            raise ValueError
        if not isinstance(hourly[name], list) or len(hourly[name]) != len(times):
            raise ValueError
    result = {}
    for i, raw in enumerate(times):
        when = datetime.strptime(raw, "%Y-%m-%dT%H:%M").replace(tzinfo=UTC)
        if when.minute or when in result:
            raise ValueError
        for name in UNITS:
            if hourly[name][i] is not None:
                number(hourly[name][i], name)
        rain, showers = hourly["rain"][i], hourly["showers"][i]
        result[when] = Weather(
            valid_at=when, hourly=True,
            wind_mph=_convert("1.609344", hourly["wind_speed_10m"][i]),
            rain_in_h=_convert("25.4", rain, showers),
            snow_in_h=_convert("2.54", hourly["snowfall"][i]),
        )
    return result


@checked("open_meteo")
def forecasts(locations, anchor, through):
    """One UTC hourly series per unique requested point. Missing hours stay absent."""
    output = {}
    for batch in batched(dict.fromkeys(locations), 20):
        data = get_json("open_meteo", URL, {
            "latitude": ",".join(str(lat) for lat, _ in batch),
            "longitude": ",".join(str(lon) for _, lon in batch),
            "timezone": "GMT", "wind_speed_unit": "kmh", "precipitation_unit": "mm",
            "hourly": ",".join(UNITS),
            "start_date": anchor.date().isoformat(),
            "end_date": min(through.date(), anchor.date() + timedelta(days=15)).isoformat(),
        }, 600)
        rows = data if isinstance(data, list) else [data]
        for index, (location, row) in enumerate(zip(batch, rows, strict=True)):
            if row.get("location_id", index) != index:
                raise ValueError
            output[location] = _series(row)
    return output
