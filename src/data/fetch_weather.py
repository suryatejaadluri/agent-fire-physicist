"""
Fetch historical weather data from Open-Meteo ERA5 reanalysis.
"""

import requests
from datetime import datetime


def fetch_era5_weather(lat: float, lon: float, start_date: str, end_date: str) -> dict:
    """
    Fetch ERA5 reanalysis weather data for a location and time range.

    Args:
        lat, lon: Location coordinates
        start_date, end_date: Date range in YYYY-MM-DD format

    Returns:
        Dict with hourly weather data.
    """
    url = "https://archive-api.open-meteo.com/v1/era5"
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,wind_gusts_10m",
    }

    print(f"Fetching ERA5 weather for ({lat}, {lon}) from {start_date} to {end_date}...")
    response = requests.get(url, params=params)
    response.raise_for_status()

    data = response.json()
    n_hours = len(data.get("hourly", {}).get("time", []))
    print(f"  Retrieved {n_hours} hourly records")
    return data


def fetch_camp_fire_weather() -> dict:
    """Fetch weather data for Camp Fire 2018."""
    return fetch_era5_weather(
        lat=39.76, lon=-121.62,
        start_date="2018-11-07", end_date="2018-11-12",
    )
