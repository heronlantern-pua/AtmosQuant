"""Point forecasts on one UTC+08 delivery grid. No observation or market joins."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
import json
import math
from statistics import fmean
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

UTC = timezone.utc
LOCAL = timezone(timedelta(hours=8))
CITIES = {
    "shenzhen": (22.54, 114.06), "beijing": (39.90, 116.40),
    "shanghai": (31.23, 121.47), "guangzhou": (23.13, 113.26),
    "hangzhou": (30.27, 120.15), "chengdu": (30.57, 104.07),
}
SOURCES = {
    "open_meteo": "https://open-meteo.com/",
    "met_no": "https://api.met.no/weatherapi/locationforecast/2.0/documentation",
}
AGENT = "AtmosQuant/1.0 (https://github.com/heronlantern-pua/AtmosQuant)"
MAX_BYTES = 1_000_000
HOUR = timedelta(hours=1)
MISSING = (None, None, None, None)


class Unavailable(Exception):
    """No recent forecast for the requested local day."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def iso(dt):
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def delivery(now):
    return (now.astimezone(LOCAL).date() + timedelta(days=1)).isoformat()


def endpoints(city):
    lat, lon = CITIES[city]
    return {
        "open_meteo": ("https://api.open-meteo.com/v1/forecast?"
                       f"latitude={lat:.2f}&longitude={lon:.2f}&hourly=temperature_2m,"
                       "wind_speed_10m,wind_speed_80m,shortwave_radiation"
                       "&wind_speed_unit=ms&timezone=UTC&forecast_days=3"),
        "met_no": ("https://api.met.no/weatherapi/locationforecast/2.0/compact?"
                   f"lat={lat:.2f}&lon={lon:.2f}"),
    }


def download(url, modified, *, timeout=7):
    headers = {"User-Agent": AGENT, "Accept": "application/json"}
    if modified:
        headers["If-Modified-Since"] = modified
    try:
        with build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=timeout) as res:
            raw = res.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES or res.status != 200:
                raise ValueError("Unexpected provider response")
            return json.loads(raw), res.headers
    except HTTPError as exc:
        if exc.code == 304 and modified:
            return None, exc.headers
        raise


def checked(value, lo, hi):
    if value is None:
        return None
    if (type(value) not in (int, float) or not math.isfinite(value)
            or not lo <= value <= hi):
        raise ValueError("Invalid forecast value")
    return value


def timestamp(value):
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.minute or when.second or when.microsecond or when.utcoffset() != timedelta(0):
        raise ValueError("Expected UTC whole hours")
    return when


def parse_open(doc):
    units = {"temperature_2m": "°C", "wind_speed_10m": "m/s", "wind_speed_80m": "m/s",
             "shortwave_radiation": "W/m²"}
    data = doc["hourly"]
    if doc["utc_offset_seconds"] != 0 or any(
            doc["hourly_units"][field] != unit or len(data[field]) != len(data["time"])
            for field, unit in units.items()):
        raise ValueError("Unexpected Open-Meteo grid")
    grid = {}
    for i, stamp in enumerate(data["time"]):
        when = timestamp(stamp + "Z")
        if when in grid:
            raise ValueError("Duplicate hour")
        grid[when] = (checked(data["temperature_2m"][i], -65, 60),
                      checked(data["wind_speed_10m"][i], 0, 100),
                      checked(data["wind_speed_80m"][i], 0, 100),
                      checked(data["shortwave_radiation"][i], 0, 1500))
    return grid


def parse_met(doc):
    props = doc["properties"]
    units = props["meta"]["units"]
    if units["air_temperature"] != "celsius" or units["wind_speed"] != "m/s":
        raise ValueError("Unexpected MET Norway units")
    grid = {}
    for item in props["timeseries"]:
        when = timestamp(item["time"])
        if when in grid:
            raise ValueError("Duplicate hour")
        values = item["data"]["instant"]["details"]
        grid[when] = (checked(values.get("air_temperature"), -65, 60),
                      checked(values.get("wind_speed"), 0, 100), None, None)
    return grid


def met_grid(previous):
    return {datetime.fromisoformat(h["timestamp"]).replace(tzinfo=LOCAL):
            (h["met_temp_c"], h["met_wind10_ms"], None, None) for h in previous["hours"]}


def provider(name, url, now, previous, fetch):
    """Reuse a valid MET response or revalidate it with its Last-Modified date."""
    prior = previous and previous.get("_met") if name == "met_no" else None
    try:
        if prior and prior.get("expires") and now < parsedate_to_datetime(prior["expires"]):
            return met_grid(previous), prior
        doc, headers = fetch(url, prior.get("modified") if prior else None)
        if name == "open_meteo":
            return parse_open(doc), {}
        meta = {"expires": headers.get("Expires"),
                "modified": headers.get("Last-Modified") or (prior or {}).get("modified")}
        if doc is None and prior:
            return met_grid(previous), meta
        return parse_met(doc), meta
    except (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError,
            AttributeError, OverflowError, RecursionError):
        return {}, {}


def gap(a, b):
    return None if a is None or b is None else round(abs(a - b), 3)


def compare(hours):
    def values(key):
        return [h[key] for h in hours if h[key] is not None]

    result = {}
    for name, field in (("temperature", "delta_c"), ("wind10", "delta_ms")):
        diffs = values(field)
        result[name] = {"pairs": len(diffs), "mae": round(fmean(diffs), 3) if diffs else None,
                        "max": max(diffs, default=None)}
    result["flagged_hours"] = sum(h["flag"] for h in hours)
    result["limits"] = {"temp_c": 3, "wind10_ms": 4}
    return result


def collect(city, now, previous=None, fetch=download):
    """Both requests are independent. Only like-for-like fields are compared."""
    day = delivery(now)
    if previous and (day != previous["day"] or previous["city"] != city):
        previous = None
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {k: pool.submit(provider, k, url, now, previous, fetch)
                for k, url in endpoints(city).items()}
        om, _ = jobs["open_meteo"].result()
        met, meta = jobs["met_no"].result()
    start = datetime.fromisoformat(day).replace(tzinfo=LOCAL)
    hours = []
    for i in range(24):
        when = start + i * HOUR
        ot, ow, hub, _ = om.get(when, MISSING)
        mt, mw, _, _ = met.get(when, MISSING)
        # Open-Meteo reports the preceding hour's mean at the interval end.
        ghi = om.get(when + HOUR, MISSING)[3]
        dt, dw = gap(ot, mt), gap(ow, mw)
        temps = [t for t in (ot, mt) if t is not None]
        hours.append(dict(timestamp=when.strftime("%Y-%m-%dT%H:%M"),
                          om_temp_c=ot, met_temp_c=mt, om_wind10_ms=ow, met_wind10_ms=mw,
                          temp_c=round(fmean(temps), 3) if temps else None,
                          wind80_ms=hub, ghi_wm2=ghi, delta_c=dt, delta_ms=dw,
                          flag=(dt or 0) >= 3 or (dw or 0) >= 4))
    coverage = {"open_meteo": sum(h["om_temp_c"] is not None for h in hours),
                "met_no": sum(h["met_temp_c"] is not None for h in hours)}
    sources = [k for k, count in coverage.items() if count]
    if not sources:
        raise Unavailable("No usable temperature forecasts")
    comparison = compare(hours)
    quality = "single"
    if len(sources) == 2:
        paired = min(comparison[k]["pairs"] for k in ("temperature", "wind10"))
        quality = "dual" if paired == 24 else "partial"
    ready = all(None not in (h["temp_c"], h["wind80_ms"], h["ghi_wm2"]) for h in hours)
    return dict(city=city, day=day, fetched_at=iso(now), timezone="UTC+08:00",
                sources=sources, coverage=coverage, quality=quality, comparison=comparison,
                risk_ready=ready, cached=False, hours=hours, _met=meta if coverage["met_no"] else {})
