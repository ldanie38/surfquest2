"""Latest measured wave readings from NOAA's National Data Buoy Center."""
from datetime import datetime, timezone
import math
import threading
import time

import requests

from flask_app import app


# One file holds every station's position and its newest reading.
LATEST_READINGS_URL = "https://www.ndbc.noaa.gov/data/latest_obs/latest_obs.txt"
MAX_DISTANCE_MILES = 50
MAX_AGE_MINUTES = 180
MAX_CLOCK_SKEW_MINUTES = 15
CACHE_SECONDS = 10 * 60
RETRY_SECONDS = 60
REQUEST_TIMEOUT = (3, 5)  # Seconds to connect, then to wait for data.
FEET_PER_METER = 3.28084
EARTH_RADIUS_MILES = 3958.8

_cache = {"readings": None, "refresh_after": 0.0}
_cache_lock = threading.Lock()


def _positive_number(value):
    """Return a finite, non-negative number, or None for NOAA's MM marker."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def parse_readings(text):
    """Return the stations in NOAA's file that report a wave height."""
    lines = text.splitlines()
    columns = lines[0].lstrip("#").split() if lines else []
    if not {"STN", "LAT", "LON", "YYYY", "MM", "DD", "hh", "mm", "WVHT", "DPD"} <= set(columns):
        raise ValueError("Unexpected NOAA file format.")

    readings = []
    for line in lines[1:]:
        if line.startswith("#"):
            continue
        row = dict(zip(columns, line.split()))
        try:
            latitude, longitude = float(row["LAT"]), float(row["LON"])
            observed_at = datetime(
                *(int(row[key]) for key in ("YYYY", "MM", "DD", "hh", "mm")),
                tzinfo=timezone.utc,
            )
        except (KeyError, ValueError):
            continue
        wave_height_m = _positive_number(row.get("WVHT"))
        if wave_height_m is None or not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            continue
        readings.append({
            "station": row["STN"],
            "latitude": latitude,
            "longitude": longitude,
            "observed_at": observed_at,
            "wave_height_m": wave_height_m,
            "wave_period": _positive_number(row.get("DPD")) or None,
        })
    return readings


def _load_readings():
    """Return cached readings, or None if NOAA can't be reached."""
    with _cache_lock:
        if time.monotonic() < _cache["refresh_after"]:
            return _cache["readings"]
        try:
            response = requests.get(LATEST_READINGS_URL, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            _cache["readings"] = parse_readings(response.text)
            _cache["refresh_after"] = time.monotonic() + CACHE_SECONDS
        except (requests.RequestException, ValueError):
            # Keep any earlier readings (their age is still checked) and wait
            # before retrying, so a NOAA outage doesn't slow every search.
            app.logger.warning("NOAA buoy readings could not be loaded.")
            _cache["refresh_after"] = time.monotonic() + RETRY_SECONDS
        return _cache["readings"]


def distance_miles(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(min(1.0, a)))


def latest_buoy_reading(latitude, longitude, local_timezone=timezone.utc):
    """Describe the closest recent wave reading.

    The status is "ok", "none" (nothing nearby), "stale" or "unavailable".
    """
    readings = _load_readings()
    if readings is None:
        return {"status": "unavailable"}

    nearby = []
    for reading in readings:
        distance = distance_miles(latitude, longitude, reading["latitude"], reading["longitude"])
        if distance <= MAX_DISTANCE_MILES:
            nearby.append((distance, reading))
    if not nearby:
        return {"status": "none", "max_distance": MAX_DISTANCE_MILES}

    now = datetime.now(timezone.utc)
    for distance, reading in sorted(nearby, key=lambda item: item[0]):
        age_minutes = (now - reading["observed_at"]).total_seconds() / 60
        if -MAX_CLOCK_SKEW_MINUTES <= age_minutes <= MAX_AGE_MINUTES:
            observed_local = reading["observed_at"].astimezone(local_timezone)
            return {
                "status": "ok",
                "station": reading["station"],
                "distance_miles": max(1, round(distance)),
                "observed_at": observed_local.strftime("%a, %b %d · %I:%M %p").replace(" 0", " "),
                "age": _age_label(age_minutes),
                "wave_height_ft": round(reading["wave_height_m"] * FEET_PER_METER, 1),
                "wave_period": reading["wave_period"],
            }
    return {"status": "stale", "max_age_hours": MAX_AGE_MINUTES // 60}


def _age_label(age_minutes):
    minutes = max(0, int(age_minutes))
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} minute{'' if minutes == 1 else 's'} ago"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} hr {minutes} min ago" if minutes else f"{hours} hr ago"
