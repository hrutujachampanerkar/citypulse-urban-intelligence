"""Automated urban alert generation and lifecycle management."""
from datetime import timedelta
from typing import List
from sqlalchemy.orm import Session
from app.core.utils import setup_logging, utc_now
from app.models.entities import (
    AirQualityObservation,
    GeographicLocation,
    TrafficObservation,
    UrbanAlert,
    UrbanIncident,
    WeatherObservation,
)

logger = setup_logging()

THRESHOLDS = {
    "temperature_high": (35.5, "warning", "Weather", "Extreme Heat Advisory"),
    "temperature_critical": (39.0, "critical", "Weather", "Severe Heatwave Warning"),
    "rainfall_heavy": (10.0, "high", "Weather", "Heavy Rainfall Alert"),
    "rainfall_extreme": (25.0, "critical", "Weather", "Extreme Monsoon Downpour"),
    "wind_high": (35.0, "warning", "Weather", "High Wind Gust Advisory"),
    "pm25_high": (60.0, "warning", "Air Quality", "Elevated PM2.5 Levels"),
    "pm25_critical": (120.0, "critical", "Air Quality", "Severe PM2.5 Pollution"),
    "aqi_high": (150.0, "high", "Air Quality", "Unhealthy Air Quality Index"),
    "congestion_high": (72.0, "high", "Traffic", "Severe Road Congestion"),
}


def _generate_alert_code(db: Session) -> str:
    count = db.query(UrbanAlert).count()
    return f"ALT-MUM-{count + 1001}"


def _create_alert_if_new(
    db: Session,
    category: str,
    location_id: int | None,
    severity: str,
    title: str,
    description: str,
    source: str,
    metric_name: str,
    metric_value: float,
    threshold_value: float,
    data_classification: str = "derived",
) -> UrbanAlert | None:
    cutoff = utc_now() - timedelta(hours=3)
    existing = (
        db.query(UrbanAlert)
        .filter(
            UrbanAlert.category == category,
            UrbanAlert.location_id == location_id,
            UrbanAlert.metric_name == metric_name,
            UrbanAlert.status.in_(["active", "acknowledged"]),
            UrbanAlert.detected_at >= cutoff,
        )
        .first()
    )
    if existing:
        existing.metric_value = round(metric_value, 2)
        return None

    alert = UrbanAlert(
        alert_code=_generate_alert_code(db),
        category=category,
        location_id=location_id,
        severity=severity,
        title=title,
        description=description,
        source=source,
        metric_name=metric_name,
        metric_value=round(metric_value, 2),
        threshold_value=threshold_value,
        data_classification=data_classification,
        status="active",
        detected_at=utc_now(),
    )
    db.add(alert)
    db.flush()

    # Also register high/critical alerts as operational urban incidents for map layer
    if severity in ("high", "critical") and location_id is not None:
        loc = db.query(GeographicLocation).filter_by(id=location_id).first()
        if loc:
            ext_id = f"INC-{alert.alert_code}"
            if not db.query(UrbanIncident).filter_by(external_id=ext_id).first():
                db.add(UrbanIncident(
                    external_id=ext_id,
                    location_id=location_id,
                    category=category,
                    title=title,
                    description=description,
                    severity=severity,
                    status="active",
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                    data_classification=data_classification,
                    reported_at=alert.detected_at,
                ))
    return alert


def evaluate_alerts(db: Session) -> List[UrbanAlert]:
    """Scan latest observations per location and raise threshold-based alerts."""
    created: List[UrbanAlert] = []
    locations = db.query(GeographicLocation).filter_by(is_active=True).all()

    for loc in locations:
        # Weather check
        w = (
            db.query(WeatherObservation)
            .filter_by(location_id=loc.id)
            .order_by(WeatherObservation.observed_at.desc())
            .first()
        )
        if w:
            if w.temperature_c is not None and w.temperature_c >= THRESHOLDS["temperature_critical"][0]:
                a = _create_alert_if_new(
                    db, "Weather", loc.id, "critical",
                    f"Severe Heatwave at {loc.name}",
                    f"Temperature reached {w.temperature_c:.1f}°C (threshold {THRESHOLDS['temperature_critical'][0]}°C).",
                    "CityPulse Weather Rule Engine", "temperature_c", w.temperature_c,
                    THRESHOLDS["temperature_critical"][0], w.data_classification,
                )
                if a: created.append(a)
            elif w.temperature_c is not None and w.temperature_c >= THRESHOLDS["temperature_high"][0]:
                a = _create_alert_if_new(
                    db, "Weather", loc.id, "warning",
                    f"Heat Advisory at {loc.name}",
                    f"Temperature is {w.temperature_c:.1f}°C (threshold {THRESHOLDS['temperature_high'][0]}°C).",
                    "CityPulse Weather Rule Engine", "temperature_c", w.temperature_c,
                    THRESHOLDS["temperature_high"][0], w.data_classification,
                )
                if a: created.append(a)

            if w.rainfall_mm is not None and w.rainfall_mm >= THRESHOLDS["rainfall_heavy"][0]:
                sev = "critical" if w.rainfall_mm >= THRESHOLDS["rainfall_extreme"][0] else "high"
                thr = THRESHOLDS["rainfall_extreme"][0] if sev == "critical" else THRESHOLDS["rainfall_heavy"][0]
                a = _create_alert_if_new(
                    db, "Weather", loc.id, sev,
                    f"Heavy Rainfall at {loc.name}",
                    f"Rainfall measured at {w.rainfall_mm:.1f} mm/h. Watch for localized waterlogging.",
                    "CityPulse Weather Rule Engine", "rainfall_mm", w.rainfall_mm, thr, w.data_classification,
                )
                if a: created.append(a)

            if w.wind_speed_kmh is not None and w.wind_speed_kmh >= THRESHOLDS["wind_high"][0]:
                a = _create_alert_if_new(
                    db, "Weather", loc.id, "warning",
                    f"Strong Winds at {loc.name}",
                    f"Wind speed reached {w.wind_speed_kmh:.1f} km/h along {loc.zone}.",
                    "CityPulse Weather Rule Engine", "wind_speed_kmh", w.wind_speed_kmh,
                    THRESHOLDS["wind_high"][0], w.data_classification,
                )
                if a: created.append(a)

        # Air quality check
        aq = (
            db.query(AirQualityObservation)
            .filter_by(location_id=loc.id)
            .order_by(AirQualityObservation.observed_at.desc())
            .first()
        )
        if aq:
            if aq.pm2_5 is not None and aq.pm2_5 >= THRESHOLDS["pm25_high"][0]:
                sev = "critical" if aq.pm2_5 >= THRESHOLDS["pm25_critical"][0] else "warning"
                thr = THRESHOLDS["pm25_critical"][0] if sev == "critical" else THRESHOLDS["pm25_high"][0]
                a = _create_alert_if_new(
                    db, "Air Quality", loc.id, sev,
                    f"High PM2.5 at {loc.name}",
                    f"PM2.5 concentration reached {aq.pm2_5:.1f} µg/m³ (WHO/CPCB guidance exceeded).",
                    "CityPulse Air Quality Rule Engine", "pm2_5", aq.pm2_5, thr, aq.data_classification,
                )
                if a: created.append(a)
            elif aq.aqi_value is not None and aq.aqi_value >= THRESHOLDS["aqi_high"][0]:
                a = _create_alert_if_new(
                    db, "Air Quality", loc.id, "high",
                    f"Elevated AQI at {loc.name}",
                    f"AQI reached {aq.aqi_value:.0f} ({aq.aqi_standard}). Sensitive groups should limit outdoor exertion.",
                    "CityPulse Air Quality Rule Engine", "aqi_value", aq.aqi_value,
                    THRESHOLDS["aqi_high"][0], aq.data_classification,
                )
                if a: created.append(a)

        # Traffic check
        tr = (
            db.query(TrafficObservation)
            .filter_by(location_id=loc.id)
            .order_by(TrafficObservation.observed_at.desc())
            .first()
        )
        if tr and tr.congestion_index >= THRESHOLDS["congestion_high"][0]:
            label = "simulated corridor model" if tr.data_classification == "simulated" else "live traffic feed"
            a = _create_alert_if_new(
                db, "Traffic", loc.id, "high",
                f"Severe Congestion: {tr.road_segment}",
                f"Congestion index at {tr.congestion_index:.0f}/100 ({tr.avg_speed_kmh:.1f} km/h vs {tr.free_flow_speed_kmh:.0f} km/h free-flow) from {label}.",
                "CityPulse Traffic Rule Engine", "congestion_index", tr.congestion_index,
                THRESHOLDS["congestion_high"][0], tr.data_classification,
            )
            if a: created.append(a)

    db.commit()
    if created:
        logger.info("Alert engine generated %d new alert(s).", len(created))
    return created
