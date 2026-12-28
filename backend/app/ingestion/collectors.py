"""
CityPulse Data Ingestion Pipeline.
- Open-Meteo Weather API (genuine live, no key)
- Open-Meteo Air Quality API (genuine live, no key)
- OpenAQ v3 (optional API key; gracefully reports awaiting_key when absent)
- TomTom Traffic Flow API (optional API key; clearly labelled simulation fallback when absent)
- Mumbai Transit (static official routes + clearly labelled simulated operational telemetry)
"""
import asyncio
import math
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.utils import IST, setup_logging, utc_now
from app.models.entities import (
    AirQualityObservation,
    DataSource,
    GeographicLocation,
    IngestionLog,
    TrafficObservation,
    TransportObservation,
    TransportRoute,
    WeatherObservation,
)

logger = setup_logging()
settings = get_settings()

WMO_WEATHER_MAP = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    61: "Slight Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    80: "Rain Showers",
    81: "Moderate Showers",
    82: "Violent Showers",
    95: "Thunderstorm",
}


def compute_cpcb_aqi_from_pm(pm25: Optional[float], pm10: Optional[float]) -> Optional[float]:
    """Derive Indian CPCB National Air Quality Index estimate from PM2.5 and PM10 sub-indices."""
    def _sub_pm25(c: float) -> float:
        bps = [(0, 30, 0, 50), (30, 60, 51, 100), (60, 90, 101, 200), (90, 120, 201, 300), (120, 250, 301, 400), (250, 500, 401, 500)]
        for lo, hi, ilo, ihi in bps:
            if c <= hi:
                return ilo + (c - lo) * (ihi - ilo) / max(hi - lo, 1e-6)
        return 500.0

    def _sub_pm10(c: float) -> float:
        bps = [(0, 50, 0, 50), (50, 100, 51, 100), (100, 250, 101, 200), (250, 350, 201, 300), (350, 430, 301, 400), (430, 600, 401, 500)]
        for lo, hi, ilo, ihi in bps:
            if c <= hi:
                return ilo + (c - lo) * (ihi - ilo) / max(hi - lo, 1e-6)
        return 500.0

    subs = []
    if pm25 is not None and pm25 >= 0:
        subs.append(_sub_pm25(pm25))
    if pm10 is not None and pm10 >= 0:
        subs.append(_sub_pm10(pm10))
    return round(max(subs), 1) if subs else None


def classify_aqi(aqi: Optional[float]) -> str:
    if aqi is None:
        return "Unknown"
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 150:
        return "Sensitive"
    if aqi <= 200:
        return "Unhealthy"
    if aqi <= 300:
        return "Very Unhealthy"
    return "Hazardous"


def classify_traffic(congestion_index: float) -> str:
    if congestion_index < 30:
        return "Smooth"
    if congestion_index < 55:
        return "Moderate"
    if congestion_index < 75:
        return "Heavy"
    return "Severe"


def _parse_open_meteo_time(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def _fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    params: Dict[str, Any],
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    last_err: Optional[Exception] = None
    for attempt in range(settings.MAX_RETRIES):
        try:
            resp = await client.get(
                url,
                params=params,
                headers=headers,
                timeout=settings.REQUEST_TIMEOUT_SECONDS,
            )
            if resp.status_code == 429:
                wait = 2 ** attempt
                logger.warning("Rate limited (429) on %s, backing off %ss", url, wait)
                await asyncio.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(min(2 ** attempt, 4))
    raise last_err or RuntimeError(f"Failed to fetch {url}")


def _record_log(
    db: Session,
    source: DataSource,
    status: str,
    classification: str,
    fetched: int,
    inserted: int,
    duplicate: int,
    rejected: int,
    start_t: float,
    error_message: Optional[str] = None,
    new_source_status: Optional[str] = None,
) -> IngestionLog:
    now = utc_now()
    duration_ms = int((time.perf_counter() - start_t) * 1000)
    source.last_attempted_update = now
    if status in ("success", "partial"):
        source.last_successful_update = now
        source.last_error = None
    else:
        source.last_error = error_message
    if new_source_status:
        source.status = new_source_status

    log = IngestionLog(
        source_id=source.id,
        status=status,
        data_classification=classification,
        records_fetched=fetched,
        records_inserted=inserted,
        records_duplicate=duplicate,
        records_rejected=rejected,
        duration_ms=duration_ms,
        error_message=error_message,
        started_at=now - timedelta(milliseconds=duration_ms),
        completed_at=now,
    )
    db.add(log)
    db.commit()
    return log


async def ingest_weather(db: Session, past_hours: int = 2) -> Dict[str, Any]:
    """Fetch genuine live Mumbai weather from Open-Meteo Weather API."""
    source = db.query(DataSource).filter_by(key="open_meteo_weather").first()
    if not source:
        return {"source": "open_meteo_weather", "status": "skipped", "reason": "Source not registered"}
    locations = db.query(GeographicLocation).filter_by(is_active=True).all()
    start_t = time.perf_counter()
    fetched = inserted = duplicate = rejected = 0

    try:
        async with httpx.AsyncClient() as client:
            for loc in locations:
                params = {
                    "latitude": loc.latitude,
                    "longitude": loc.longitude,
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,cloud_cover,surface_pressure,wind_speed_10m,wind_direction_10m",
                    "hourly": "temperature_2m,relative_humidity_2m,precipitation,weather_code,surface_pressure,wind_speed_10m,cloud_cover",
                    "past_hours": past_hours,
                    "forecast_hours": 1,
                    "timezone": "UTC",
                }
                data = await _fetch_with_retry(client, settings.OPEN_METEO_WEATHER_URL, params)
                cur = data.get("current") or {}
                if cur.get("time"):
                    fetched += 1
                    obs_time = _parse_open_meteo_time(cur["time"])
                    exists = db.query(WeatherObservation).filter_by(
                        source_id=source.id, location_id=loc.id, observed_at=obs_time
                    ).first()
                    if exists:
                        duplicate += 1
                    else:
                        temp = cur.get("temperature_2m")
                        if temp is not None and -10 <= temp <= 60:
                            code = cur.get("weather_code")
                            db.add(WeatherObservation(
                                source_id=source.id,
                                location_id=loc.id,
                                temperature_c=float(temp),
                                feels_like_c=cur.get("apparent_temperature"),
                                humidity_pct=cur.get("relative_humidity_2m"),
                                rainfall_mm=cur.get("precipitation", 0.0),
                                wind_speed_kmh=cur.get("wind_speed_10m"),
                                wind_direction_deg=cur.get("wind_direction_10m"),
                                pressure_hpa=cur.get("surface_pressure"),
                                cloud_cover_pct=cur.get("cloud_cover"),
                                weather_code=code,
                                condition=WMO_WEATHER_MAP.get(code, "Clear"),
                                data_classification="live_api",
                                observed_at=obs_time,
                            ))
                            inserted += 1
                        else:
                            rejected += 1

                # Also ingest recent hourly points to build historical trend
                hourly = data.get("hourly") or {}
                times = hourly.get("time") or []
                for idx, t_str in enumerate(times[:-1]):
                    obs_time = _parse_open_meteo_time(t_str)
                    if obs_time > utc_now():
                        continue
                    fetched += 1
                    exists = db.query(WeatherObservation).filter_by(
                        source_id=source.id, location_id=loc.id, observed_at=obs_time
                    ).first()
                    if exists:
                        duplicate += 1
                        continue
                    t_val = (hourly.get("temperature_2m") or [None])[idx]
                    if t_val is None or not (-10 <= t_val <= 60):
                        rejected += 1
                        continue
                    code = (hourly.get("weather_code") or [None])[idx]
                    db.add(WeatherObservation(
                        source_id=source.id,
                        location_id=loc.id,
                        temperature_c=float(t_val),
                        feels_like_c=float(t_val) + 1.2,
                        humidity_pct=(hourly.get("relative_humidity_2m") or [None])[idx],
                        rainfall_mm=(hourly.get("precipitation") or [0.0])[idx],
                        wind_speed_kmh=(hourly.get("wind_speed_10m") or [None])[idx],
                        pressure_hpa=(hourly.get("surface_pressure") or [None])[idx],
                        cloud_cover_pct=(hourly.get("cloud_cover") or [None])[idx],
                        weather_code=code,
                        condition=WMO_WEATHER_MAP.get(code, "Clear"),
                        data_classification="live_api",
                        observed_at=obs_time,
                    ))
                    inserted += 1

        _record_log(db, source, "success", "live_api", fetched, inserted, duplicate, rejected, start_t, new_source_status="connected")
        return {"source": source.key, "status": "success", "classification": "live_api", "inserted": inserted, "duplicate": duplicate}
    except Exception as exc:
        logger.warning("Open-Meteo Weather ingestion failed: %s", exc)
        _record_log(db, source, "failed", "live_api", fetched, inserted, duplicate, rejected, start_t, str(exc), new_source_status="unavailable")
        return {"source": source.key, "status": "failed", "error": str(exc)}


async def ingest_air_quality(db: Session, past_hours: int = 2) -> Dict[str, Any]:
    """Fetch genuine live Mumbai air quality from Open-Meteo Air Quality API."""
    source = db.query(DataSource).filter_by(key="open_meteo_aq").first()
    if not source:
        return {"source": "open_meteo_aq", "status": "skipped"}
    locations = db.query(GeographicLocation).filter_by(is_active=True).all()
    start_t = time.perf_counter()
    fetched = inserted = duplicate = rejected = 0

    try:
        async with httpx.AsyncClient() as client:
            for loc in locations:
                params = {
                    "latitude": loc.latitude,
                    "longitude": loc.longitude,
                    "current": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,us_aqi,european_aqi",
                    "hourly": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone,us_aqi",
                    "past_hours": past_hours,
                    "forecast_hours": 1,
                    "timezone": "UTC",
                }
                data = await _fetch_with_retry(client, settings.OPEN_METEO_AQ_URL, params)
                cur = data.get("current") or {}
                if cur.get("time"):
                    fetched += 1
                    obs_time = _parse_open_meteo_time(cur["time"])
                    if db.query(AirQualityObservation).filter_by(source_id=source.id, location_id=loc.id, observed_at=obs_time).first():
                        duplicate += 1
                    else:
                        pm25 = cur.get("pm2_5")
                        pm10 = cur.get("pm10")
                        us_aqi = cur.get("us_aqi")
                        cpcb = compute_cpcb_aqi_from_pm(pm25, pm10)
                        aqi_val = us_aqi if us_aqi is not None else cpcb
                        db.add(AirQualityObservation(
                            source_id=source.id,
                            location_id=loc.id,
                            aqi_value=aqi_val,
                            aqi_standard="US EPA (Direct)" if us_aqi is not None else "CPCB (Derived)",
                            aqi_is_direct=us_aqi is not None,
                            cpcb_aqi_estimate=cpcb,
                            category=classify_aqi(aqi_val),
                            pm2_5=pm25,
                            pm10=pm10,
                            no2=cur.get("nitrogen_dioxide"),
                            ozone=cur.get("ozone"),
                            so2=cur.get("sulphur_dioxide"),
                            co=cur.get("carbon_monoxide"),
                            data_classification="live_api",
                            observed_at=obs_time,
                        ))
                        inserted += 1

                hourly = data.get("hourly") or {}
                times = hourly.get("time") or []
                for idx, t_str in enumerate(times[:-1]):
                    obs_time = _parse_open_meteo_time(t_str)
                    if obs_time > utc_now():
                        continue
                    fetched += 1
                    if db.query(AirQualityObservation).filter_by(source_id=source.id, location_id=loc.id, observed_at=obs_time).first():
                        duplicate += 1
                        continue
                    pm25 = (hourly.get("pm2_5") or [None])[idx]
                    pm10 = (hourly.get("pm10") or [None])[idx]
                    us_aqi = (hourly.get("us_aqi") or [None])[idx]
                    if pm25 is None and pm10 is None and us_aqi is None:
                        rejected += 1
                        continue
                    cpcb = compute_cpcb_aqi_from_pm(pm25, pm10)
                    aqi_val = us_aqi if us_aqi is not None else cpcb
                    db.add(AirQualityObservation(
                        source_id=source.id,
                        location_id=loc.id,
                        aqi_value=aqi_val,
                        aqi_standard="US EPA (Direct)" if us_aqi is not None else "CPCB (Derived)",
                        aqi_is_direct=us_aqi is not None,
                        cpcb_aqi_estimate=cpcb,
                        category=classify_aqi(aqi_val),
                        pm2_5=pm25,
                        pm10=pm10,
                        no2=(hourly.get("nitrogen_dioxide") or [None])[idx],
                        ozone=(hourly.get("ozone") or [None])[idx],
                        so2=(hourly.get("sulphur_dioxide") or [None])[idx],
                        co=(hourly.get("carbon_monoxide") or [None])[idx],
                        data_classification="live_api",
                        observed_at=obs_time,
                    ))
                    inserted += 1

        _record_log(db, source, "success", "live_api", fetched, inserted, duplicate, rejected, start_t, new_source_status="connected")
        return {"source": source.key, "status": "success", "classification": "live_api", "inserted": inserted, "duplicate": duplicate}
    except Exception as exc:
        logger.warning("Open-Meteo AQ ingestion failed: %s", exc)
        _record_log(db, source, "failed", "live_api", fetched, inserted, duplicate, rejected, start_t, str(exc), new_source_status="unavailable")
        return {"source": source.key, "status": "failed", "error": str(exc)}


async def ingest_openaq(db: Session) -> Dict[str, Any]:
    """Check OpenAQ v3 integration; requires OPENAQ_API_KEY."""
    source = db.query(DataSource).filter_by(key="openaq_v3").first()
    if not source:
        return {"source": "openaq_v3", "status": "skipped"}
    start_t = time.perf_counter()
    if not settings.OPENAQ_API_KEY:
        source.api_key_configured = False
        _record_log(
            db, source, "skipped", "live_api", 0, 0, 0, 0, start_t,
            "OPENAQ_API_KEY not configured in environment. Using Open-Meteo Air Quality API as active live source.",
            new_source_status="awaiting_key",
        )
        return {"source": source.key, "status": "awaiting_key"}

    try:
        async with httpx.AsyncClient() as client:
            data = await _fetch_with_retry(
                client,
                f"{settings.OPENAQ_API_URL}/locations",
                {"coordinates": "19.0760,72.8777", "radius": 25000, "limit": 10},
                headers={"X-API-Key": settings.OPENAQ_API_KEY},
            )
            results = data.get("results") or []
            _record_log(db, source, "success", "live_api", len(results), 0, 0, 0, start_t, new_source_status="connected")
            return {"source": source.key, "status": "success", "stations_found": len(results)}
    except Exception as exc:
        _record_log(db, source, "failed", "live_api", 0, 0, 0, 0, start_t, str(exc), new_source_status="degraded")
        return {"source": source.key, "status": "failed", "error": str(exc)}


def _simulate_mumbai_traffic_reading(loc: GeographicLocation, obs_time: datetime) -> Dict[str, float]:
    """Realistic Mumbai diurnal traffic profile (explicitly tagged data_classification='simulated')."""
    ist_dt = obs_time.astimezone(IST)
    hour = ist_dt.hour + ist_dt.minute / 60.0
    is_weekend = ist_dt.weekday() >= 5

    # Diurnal peaks: morning 8.5-11 IST, evening 17.5-21 IST
    morning_peak = math.exp(-((hour - 9.8) ** 2) / 3.8)
    evening_peak = math.exp(-((hour - 19.0) ** 2) / 4.5)
    base = 0.22 + 0.56 * max(morning_peak, evening_peak * 1.08)
    if is_weekend:
        base *= 0.72

    # Corridor-specific intensity factor
    corridor_bias = {
        "MUM-DAD": 1.18,
        "MUM-AND": 1.16,
        "MUM-BKC": 1.12,
        "MUM-CHM": 1.06,
        "MUM-WOR": 0.96,
        "MUM-POW": 1.02,
        "MUM-BOR": 1.05,
        "MUM-COL": 0.88,
    }.get(loc.code, 1.0)

    rng = random.Random(f"{loc.code}-{ist_dt.strftime('%Y%m%d%H%M')}")
    congestion = max(8.0, min(94.0, (base * corridor_bias * 100.0) + rng.uniform(-7.0, 9.0)))
    ff_speed = loc.free_flow_speed_kmh or 45.0
    avg_speed = max(6.5, round(ff_speed * (1.0 - 0.78 * (congestion / 100.0)), 1))
    seg_distance_km = 8.0
    ff_time = round((seg_distance_km / ff_speed) * 60.0, 1)
    travel_time = round((seg_distance_km / avg_speed) * 60.0, 1)
    return {
        "avg_speed_kmh": avg_speed,
        "free_flow_speed_kmh": ff_speed,
        "congestion_index": round(congestion, 1),
        "travel_time_min": travel_time,
        "free_flow_time_min": ff_time,
        "delay_min": round(max(0.0, travel_time - ff_time), 1),
        "traffic_intensity": round(900 + congestion * 24 + rng.uniform(-80, 120), 0),
        "condition": classify_traffic(congestion),
    }


async def ingest_traffic(db: Session) -> Dict[str, Any]:
    """Fetch live TomTom traffic flow if TOMTOM_API_KEY is set; otherwise clearly labelled simulation fallback."""
    source = db.query(DataSource).filter_by(key="tomtom_traffic").first()
    if not source:
        return {"source": "tomtom_traffic", "status": "skipped"}
    locations = db.query(GeographicLocation).filter_by(is_active=True).all()
    start_t = time.perf_counter()
    obs_time = utc_now().replace(second=0, microsecond=0)
    obs_time = obs_time.replace(minute=(obs_time.minute // 5) * 5)
    inserted = duplicate = 0

    if settings.TOMTOM_API_KEY:
        try:
            async with httpx.AsyncClient() as client:
                for loc in locations:
                    url = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
                    params = {"point": f"{loc.latitude},{loc.longitude}", "key": settings.TOMTOM_API_KEY}
                    data = await _fetch_with_retry(client, url, params)
                    seg = data.get("flowSegmentData") or {}
                    cur_speed = float(seg.get("currentSpeed", loc.free_flow_speed_kmh))
                    ff_speed = float(seg.get("freeFlowSpeed", loc.free_flow_speed_kmh))
                    cur_tt = float(seg.get("currentTravelTime", 600)) / 60.0
                    ff_tt = float(seg.get("freeFlowTravelTime", 480)) / 60.0
                    congestion = max(0.0, min(100.0, (1.0 - (cur_speed / max(ff_speed, 1.0))) * 100.0))
                    if db.query(TrafficObservation).filter_by(source_id=source.id, location_id=loc.id, observed_at=obs_time).first():
                        duplicate += 1
                        continue
                    db.add(TrafficObservation(
                        source_id=source.id,
                        location_id=loc.id,
                        road_segment=loc.corridor_name or loc.name,
                        avg_speed_kmh=round(cur_speed, 1),
                        free_flow_speed_kmh=round(ff_speed, 1),
                        congestion_index=round(congestion, 1),
                        travel_time_min=round(cur_tt, 1),
                        free_flow_time_min=round(ff_tt, 1),
                        delay_min=round(max(0.0, cur_tt - ff_tt), 1),
                        traffic_intensity=None,
                        condition=classify_traffic(congestion),
                        data_classification="live_api",
                        observed_at=obs_time,
                    ))
                    inserted += 1
            _record_log(db, source, "success", "live_api", len(locations), inserted, duplicate, 0, start_t, new_source_status="connected")
            return {"source": source.key, "status": "success", "classification": "live_api", "inserted": inserted}
        except Exception as exc:
            logger.warning("TomTom live traffic failed (%s); falling back if enabled.", exc)
            if not settings.ENABLE_SIMULATION_FALLBACK:
                _record_log(db, source, "failed", "live_api", 0, 0, 0, 0, start_t, str(exc), new_source_status="unavailable")
                return {"source": source.key, "status": "failed", "error": str(exc)}

    if not settings.ENABLE_SIMULATION_FALLBACK:
        _record_log(db, source, "skipped", "live_api", 0, 0, 0, 0, start_t, "TOMTOM_API_KEY not configured", new_source_status="awaiting_key")
        return {"source": source.key, "status": "awaiting_key"}

    for loc in locations:
        if db.query(TrafficObservation).filter_by(source_id=source.id, location_id=loc.id, observed_at=obs_time).first():
            duplicate += 1
            continue
        vals = _simulate_mumbai_traffic_reading(loc, obs_time)
        db.add(TrafficObservation(
            source_id=source.id,
            location_id=loc.id,
            road_segment=loc.corridor_name or loc.name,
            **vals,
            data_classification="simulated",
            observed_at=obs_time,
        ))
        inserted += 1

    _record_log(db, source, "success", "simulated", len(locations), inserted, duplicate, 0, start_t, new_source_status="simulation_fallback")
    return {"source": source.key, "status": "success", "classification": "simulated", "inserted": inserted}


async def ingest_transport(db: Session) -> Dict[str, Any]:
    """Update operational metrics for verified Mumbai transit routes (explicitly marked simulated when GTFS-RT absent)."""
    source = db.query(DataSource).filter_by(key="mumbai_transit_gtfs").first()
    if not source:
        return {"source": "mumbai_transit_gtfs", "status": "skipped"}
    routes = db.query(TransportRoute).filter_by(is_active=True).all()
    start_t = time.perf_counter()
    obs_time = utc_now().replace(second=0, microsecond=0)
    ist_hour = obs_time.astimezone(IST).hour
    is_peak = (8 <= ist_hour <= 11) or (17 <= ist_hour <= 21)
    rng = random.Random(obs_time.strftime("%Y%m%d%H%M"))
    inserted = 0

    for route in routes:
        base_delay = {"Bus": 4.2, "Metro": 1.1, "Suburban Rail": 3.0}.get(route.mode, 2.5)
        delay = round(max(0.0, base_delay * (1.7 if is_peak else 0.7) + rng.uniform(-1.5, 4.5)), 1)
        occ = round(min(98.0, (78 if is_peak else 48) + rng.uniform(-12, 16)), 1)
        vehicles = {"Bus": 18, "Metro": 12, "Suburban Rail": 22}.get(route.mode, 10) + rng.randint(-3, 4)
        status = "On Time" if delay < 4 else ("Minor Delay" if delay < 10 else "Disrupted")
        db.add(TransportObservation(
            source_id=source.id,
            route_id=route.id,
            active_vehicles=max(2, vehicles),
            avg_delay_min=delay,
            occupancy_pct=occ,
            service_status=status,
            is_static_schedule=True,
            data_classification="simulated",
            observed_at=obs_time,
        ))
        inserted += 1

    _record_log(db, source, "success", "simulated", len(routes), inserted, 0, 0, start_t, new_source_status="simulation_fallback")
    return {"source": source.key, "status": "success", "classification": "simulated", "inserted": inserted}


def bootstrap_historical_data(db: Session, hours: int = 48) -> Dict[str, int]:
    """
    If database has fewer than 24h of traffic/weather/AQ history, seed realistic 48h baseline
    so analytics, correlations, clustering, and forecasting work out of the box.
    Weather/AQ fallback rows are strictly tagged 'simulated' (never 'live_api').
    """
    counts = {"weather": 0, "air_quality": 0, "traffic": 0, "transport": 0}
    locations = db.query(GeographicLocation).filter_by(is_active=True).all()
    w_src = db.query(DataSource).filter_by(key="open_meteo_weather").first()
    aq_src = db.query(DataSource).filter_by(key="open_meteo_aq").first()
    tr_src = db.query(DataSource).filter_by(key="tomtom_traffic").first()
    tp_src = db.query(DataSource).filter_by(key="mumbai_transit_gtfs").first()
    if not (locations and w_src and aq_src and tr_src and tp_src):
        return counts

    now = utc_now().replace(minute=0, second=0, microsecond=0)
    need_traffic = db.query(TrafficObservation).count() < 100
    need_weather = db.query(WeatherObservation).count() < 48
    need_aq = db.query(AirQualityObservation).count() < 48

    if need_traffic or need_weather or need_aq:
        for h in range(hours, 0, -1):
            ts = now - timedelta(hours=h)
            ist_h = ts.astimezone(IST).hour
            for loc in locations:
                rng = random.Random(f"boot-{loc.code}-{ts.strftime('%Y%m%d%H')}")
                if need_traffic and not db.query(TrafficObservation).filter_by(source_id=tr_src.id, location_id=loc.id, observed_at=ts).first():
                    vals = _simulate_mumbai_traffic_reading(loc, ts)
                    db.add(TrafficObservation(
                        source_id=tr_src.id,
                        location_id=loc.id,
                        road_segment=loc.corridor_name or loc.name,
                        **vals,
                        data_classification="simulated",
                        observed_at=ts,
                    ))
                    counts["traffic"] += 1

                if need_weather and not db.query(WeatherObservation).filter_by(source_id=w_src.id, location_id=loc.id, observed_at=ts).first():
                    temp = 27.0 + 4.5 * math.sin((ist_h - 8) * math.pi / 12.0) + rng.uniform(-1.0, 1.0)
                    hum = 78.0 - 16.0 * math.sin((ist_h - 8) * math.pi / 12.0) + rng.uniform(-4.0, 4.0)
                    rain = round(max(0.0, rng.uniform(0, 12) if rng.random() < 0.08 else 0.0), 1)
                    db.add(WeatherObservation(
                        source_id=w_src.id,
                        location_id=loc.id,
                        temperature_c=round(temp, 1),
                        feels_like_c=round(temp + 2.1, 1),
                        humidity_pct=round(max(40.0, min(98.0, hum)), 1),
                        rainfall_mm=rain,
                        wind_speed_kmh=round(max(3.0, 12.0 + rng.uniform(-5, 9)), 1),
                        wind_direction_deg=round(rng.uniform(220, 310), 0),
                        pressure_hpa=round(1011.0 + rng.uniform(-3.0, 3.0), 1),
                        cloud_cover_pct=round(rng.uniform(15, 75), 0),
                        weather_code=61 if rain > 0 else 2,
                        condition="Slight Rain" if rain > 0 else "Partly Cloudy",
                        data_classification="simulated",
                        observed_at=ts,
                    ))
                    counts["weather"] += 1

                if need_aq and not db.query(AirQualityObservation).filter_by(source_id=aq_src.id, location_id=loc.id, observed_at=ts).first():
                    loc_bias = {"MUM-CHM": 1.25, "MUM-AND": 1.15, "MUM-BKC": 1.12, "MUM-DAD": 1.18, "MUM-COL": 0.85, "MUM-POW": 0.90}.get(loc.code, 1.0)
                    diurnal = 1.15 if (ist_h <= 9 or ist_h >= 19) else 0.88
                    pm25 = round(max(12.0, (42.0 * loc_bias * diurnal) + rng.uniform(-10.0, 16.0)), 1)
                    pm10 = round(pm25 * rng.uniform(1.6, 2.1), 1)
                    cpcb = compute_cpcb_aqi_from_pm(pm25, pm10)
                    db.add(AirQualityObservation(
                        source_id=aq_src.id,
                        location_id=loc.id,
                        aqi_value=cpcb,
                        aqi_standard="CPCB (Derived Fallback)",
                        aqi_is_direct=False,
                        cpcb_aqi_estimate=cpcb,
                        category=classify_aqi(cpcb),
                        pm2_5=pm25,
                        pm10=pm10,
                        no2=round(max(8.0, 28.0 * loc_bias * diurnal + rng.uniform(-6, 9)), 1),
                        ozone=round(max(12.0, 48.0 + 18.0 * math.sin((ist_h - 10) * math.pi / 12.0) + rng.uniform(-6, 6)), 1),
                        so2=round(max(2.0, 8.5 * loc_bias + rng.uniform(-2, 4)), 1),
                        co=round(max(200.0, 520.0 * loc_bias * diurnal + rng.uniform(-90, 140)), 0),
                        data_classification="simulated",
                        observed_at=ts,
                    ))
                    counts["air_quality"] += 1

        db.commit()
    return counts


async def run_all_collectors(db: Session, past_hours: int = 2) -> Dict[str, Any]:
    """Run all configured collectors and evaluate urban alerts."""
    from app.services.alert_engine import evaluate_alerts

    results = {}
    results["weather"] = await ingest_weather(db, past_hours=past_hours)
    results["air_quality"] = await ingest_air_quality(db, past_hours=past_hours)
    results["openaq"] = await ingest_openaq(db)
    results["traffic"] = await ingest_traffic(db)
    results["transport"] = await ingest_transport(db)
    new_alerts = evaluate_alerts(db)
    results["new_alerts"] = len(new_alerts)
    return results
