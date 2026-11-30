import csv
import io
import math
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import requests

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
NASA_EONET_URL = "https://eonet.gsfc.nasa.gov/api/v3/events"
NASA_FIRMS_BASE = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
REQUEST_TIMEOUT = 8


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def compute_consecutive_dry_days(daily_rain: List[Optional[float]]) -> int:
    valid = [float(v) if v is not None else 0.0 for v in daily_rain]
    count = 0
    for rain_val in reversed(valid):
        if rain_val < 1.0:
            count += 1
        else:
            break
    return count


def fetch_open_meteo_weather(lat: float, lng: float) -> Optional[Dict]:
    params = {
        "latitude": lat,
        "longitude": lng,
        "current": "temperature_2m,relative_humidity_2m,precipitation",
        "daily": "precipitation_sum,temperature_2m_max",
        "past_days": 30,
        "forecast_days": 1,
        "timezone": "Asia/Jakarta",
    }
    try:
        resp = requests.get(OPEN_METEO_URL, params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        current = data.get("current", {})
        daily = data.get("daily", {})
        rain_series = daily.get("precipitation_sum", [])
        temp_max_series = daily.get("temperature_2m_max", [])

        temp_now = current.get("temperature_2m")
        if temp_now is None and temp_max_series:
            temp_now = temp_max_series[-1]
        hum_now = current.get("relative_humidity_2m")
        rain_today = rain_series[-1] if rain_series and rain_series[-1] is not None else current.get("precipitation", 0.0)
        dry_days = compute_consecutive_dry_days(rain_series)

        return {
            "temp_c": round(float(temp_now if temp_now is not None else 31.0), 1),
            "humidity_pct": round(max(0.0, min(100.0, float(hum_now if hum_now is not None else 70.0))), 1),
            "rain_mm": round(max(0.0, float(rain_today if rain_today is not None else 0.0)), 1),
            "days_without_rain": int(max(0, min(60, dry_days))),
            "weather_source": "Open-Meteo Live API",
            "is_live": True,
        }
    except Exception:
        return None


def fetch_nasa_hotspots() -> Tuple[List[Tuple[float, float]], str, bool]:
    firms_key = os.getenv("NASA_FIRMS_MAP_KEY", "").strip()
    if firms_key:
        url = f"{NASA_FIRMS_BASE}/{firms_key}/VIIRS_SNPP_NRT/100.5,0.2,103.5,2.2/7"
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            points = []
            reader = csv.DictReader(io.StringIO(resp.text))
            for row in reader:
                lat = row.get("latitude")
                lon = row.get("longitude")
                if lat and lon:
                    points.append((float(lat), float(lon)))
            return points, "NASA FIRMS VIIRS Live (7d)", True
        except Exception:
            pass

    try:
        params = {
            "category": "wildfires",
            "days": 7,
            "bbox": "100.0,2.5,104.0,-0.5",
        }
        resp = requests.get(NASA_EONET_URL, params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        points = []
        for ev in payload.get("events", []):
            for geom in ev.get("geometry", []):
                coords = geom.get("coordinates", [])
                if isinstance(coords, list) and len(coords) >= 2 and isinstance(coords[0], (int, float)):
                    points.append((float(coords[1]), float(coords[0])))
        return points, "NASA EONET Wildfire Live (7d)", True
    except Exception:
        return [], "Database Cache (Offline Fallback)", False


def count_nearby_hotspots(lat: float, lng: float, points: List[Tuple[float, float]], radius_km: float = 35.0) -> int:
    total = 0
    for plat, plng in points:
        if haversine_km(lat, lng, plat, plng) <= radius_km:
            total += 1
    return total


def fetch_realtime_for_regions(regions: List[Dict]) -> List[Dict]:
    hotspot_points, hotspot_source, hotspot_live = fetch_nasa_hotspots()

    def _fetch_one(reg: Dict) -> Dict:
        weather = fetch_open_meteo_weather(reg["center_lat"], reg["center_lng"])
        if weather is not None:
            hotspots = (
                count_nearby_hotspots(reg["center_lat"], reg["center_lng"], hotspot_points)
                if hotspot_live
                else reg["default_hotspots_7d"]
            )
            return {
                "region_code": reg["id"],
                "region_id": reg["region_id"],
                "days_without_rain": weather["days_without_rain"],
                "peat": reg["peat"],
                "hotspots_7d": int(hotspots),
                "temp_c": weather["temp_c"],
                "humidity_pct": weather["humidity_pct"],
                "rain_mm": weather["rain_mm"],
                "weather_source": weather["weather_source"],
                "hotspot_source": hotspot_source,
                "is_live": True,
                "fetched_at": datetime.utcnow(),
            }

        return {
            "region_code": reg["id"],
            "region_id": reg["region_id"],
            "days_without_rain": reg["default_days_without_rain"],
            "peat": reg["peat"],
            "hotspots_7d": reg["default_hotspots_7d"],
            "temp_c": reg["default_temp_c"],
            "humidity_pct": reg["default_humidity_pct"],
            "rain_mm": reg["default_rain_mm"],
            "weather_source": "Database Fallback",
            "hotspot_source": "Database Fallback",
            "is_live": False,
            "fetched_at": datetime.utcnow(),
        }

    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(_fetch_one, regions))
    return results
