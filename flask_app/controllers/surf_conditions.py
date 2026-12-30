from datetime import datetime, timedelta, timezone
import math

import requests
from flask import render_template, request

from flask_app import app
from flask_app.buoys import latest_buoy_reading


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
MARINE_FORECAST_URL = "https://marine-api.open-meteo.com/v1/marine"
WEATHER_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT_SECONDS = 12


@app.route("/conditions")
def conditions():
    return render_template("conditions.html")


def _coordinates_from_form(form):
    latitude_text = (form.get("latitude") or "").strip()
    longitude_text = (form.get("longitude") or "").strip()

    if bool(latitude_text) != bool(longitude_text):
        raise ValueError("Enter both latitude and longitude, or leave both blank.")

    if latitude_text and longitude_text:
        try:
            latitude = float(latitude_text)
            longitude = float(longitude_text)
        except ValueError as exc:
            raise ValueError("Latitude and longitude must be numbers.") from exc
        if not math.isfinite(latitude) or not -90 <= latitude <= 90:
            raise ValueError("Latitude must be between -90 and 90.")
        if not math.isfinite(longitude) or not -180 <= longitude <= 180:
            raise ValueError("Longitude must be between -180 and 180.")
        return latitude, longitude

    location = (form.get("location") or "").strip()
    country = (form.get("country") or "").strip()
    province = (form.get("province") or "").strip()
    if not location:
        raise ValueError("Enter a beach or coastal location.")

    search_name = ", ".join(part for part in (location, province, country) if part)
    response = requests.get(
        GEOCODING_URL,
        params={"name": search_name, "count": 1, "language": "en", "format": "json"},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    results = response.json().get("results") or []
    if not results:
        raise ValueError(f"Could not find '{search_name}'. Try a more specific location or enter coordinates.")
    return float(results[0]["latitude"]), float(results[0]["longitude"])


def _number_at(hourly, key, index):
    values = (hourly or {}).get(key) or []
    if index >= len(values) or values[index] is None:
        return None
    try:
        number = float(values[index])
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _first_future_hour(times, utc_offset_seconds):
    # Open-Meteo returns local times without an offset when timezone=auto.
    local_timezone = timezone(timedelta(seconds=utc_offset_seconds))
    now = datetime.now(timezone.utc)
    for index, value in enumerate(times):
        try:
            forecast_time = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            continue
        if forecast_time.tzinfo is None:
            forecast_time = forecast_time.replace(tzinfo=local_timezone)
        if forecast_time >= now:
            return index
    return len(times)


def _display_time(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.strftime("%a, %b %d · %I:%M %p").replace(" 0", " ")
    except ValueError:
        return str(value)


def _rounded(value, places=1):
    return round(value, places) if value is not None else None


@app.route("/surf_conditions", methods=["POST"])
def surf_conditions():
    location = (request.form.get("location") or "").strip()
    country = (request.form.get("country") or "").strip()
    province = (request.form.get("province") or "").strip()

    try:
        latitude, longitude = _coordinates_from_form(request.form)
    except ValueError as exc:
        return render_template("error.html", message=str(exc)), 400
    except requests.RequestException:
        return render_template(
            "error.html",
            message="Location lookup is temporarily unavailable. Please try again in a few minutes.",
        ), 503

    try:
        marine_response = requests.get(
            MARINE_FORECAST_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "hourly": "wave_height,wave_direction,wave_period,swell_wave_height,swell_wave_direction,swell_wave_period",
                "forecast_days": 7,
                "timezone": "auto",
                "cell_selection": "sea",
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        marine_response.raise_for_status()
        marine_data = marine_response.json()

        weather_response = requests.get(
            WEATHER_FORECAST_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "hourly": "temperature_2m,wind_speed_10m,wind_direction_10m,precipitation_probability",
                "forecast_days": 7,
                "timezone": "auto",
                "temperature_unit": "fahrenheit",
                "wind_speed_unit": "mph",
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        weather_response.raise_for_status()
        weather_data = weather_response.json()
    except (requests.RequestException, KeyError, TypeError, ValueError):
        app.logger.warning("Open-Meteo forecast request failed for the submitted location.")
        return render_template(
            "error.html",
            message="The forecast is temporarily unavailable. Please try again in a few minutes.",
        ), 503

    marine_hourly = marine_data.get("hourly") or {}
    weather_hourly = weather_data.get("hourly") or {}
    times = marine_hourly.get("time") or []
    weather_times = weather_hourly.get("time") or []
    if not times or not weather_times:
        return render_template(
            "error.html",
            message="The forecast provider did not return hourly data for this location.",
        ), 503

    weather_index_by_time = {value: index for index, value in enumerate(weather_times)}
    utc_offset_seconds = marine_data.get("utc_offset_seconds") or 0
    start_index = _first_future_hour(times, utc_offset_seconds)
    forecast_hours = []

    for marine_index in range(start_index, min(start_index + 24, len(times))):
        time_value = times[marine_index]
        weather_index = weather_index_by_time.get(time_value)
        if weather_index is None:
            continue

        wave_height_m = _number_at(marine_hourly, "wave_height", marine_index)
        swell_height_m = _number_at(marine_hourly, "swell_wave_height", marine_index)
        forecast_hours.append({
            "time": _display_time(time_value),
            "wave_height_ft": _rounded(wave_height_m * 3.28084, 1) if wave_height_m is not None else None,
            "wave_direction": _rounded(_number_at(marine_hourly, "wave_direction", marine_index), 0),
            "wave_period": _rounded(_number_at(marine_hourly, "wave_period", marine_index), 1),
            "swell_height_ft": _rounded(swell_height_m * 3.28084, 1) if swell_height_m is not None else None,
            "swell_direction": _rounded(_number_at(marine_hourly, "swell_wave_direction", marine_index), 0),
            "swell_period": _rounded(_number_at(marine_hourly, "swell_wave_period", marine_index), 1),
            "wind_speed_mph": _rounded(_number_at(weather_hourly, "wind_speed_10m", weather_index), 1),
            "wind_direction": _rounded(_number_at(weather_hourly, "wind_direction_10m", weather_index), 0),
            "air_temperature_f": _rounded(_number_at(weather_hourly, "temperature_2m", weather_index), 1),
            "precipitation_probability": _rounded(
                _number_at(weather_hourly, "precipitation_probability", weather_index), 0
            ),
        })

    if not forecast_hours:
        return render_template(
            "error.html",
            message="The forecast provider did not return matching marine and weather times for this location.",
        ), 503

    location_label = ", ".join(part for part in (location, province, country) if part)
    if not location_label:
        location_label = f"{latitude:.4f}, {longitude:.4f}"

    buoy = latest_buoy_reading(
        latitude, longitude, timezone(timedelta(seconds=utc_offset_seconds))
    )

    return render_template(
        "surf_conditions.html",
        location=location_label,
        latitude=latitude,
        longitude=longitude,
        forecast_hours=forecast_hours,
        current=forecast_hours[0],
        buoy=buoy,
    )


@app.route("/test_geocoding", methods=["GET"])
def test_geocoding():
    try:
        latitude, longitude = _coordinates_from_form({"location": "Long Beach", "province": "New York"})
        message = f"Latitude: {latitude}, Longitude: {longitude}"
    except (ValueError, requests.RequestException):
        message = "Location lookup is temporarily unavailable."
    return render_template("test_geocoding.html", message=message)
