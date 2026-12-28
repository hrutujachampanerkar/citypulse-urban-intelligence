from datetime import timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.analytics.engine import (
    compute_traffic_clustering,
    compute_weather_pollution_correlation,
    detect_anomalies,
    generate_forecasts,
)
from app.core.utils import IST, to_iso_ist, to_iso_utc, utc_now
from app.database.session import get_db
from app.ingestion.collectors import (
    bootstrap_historical_data,
    ingest_air_quality,
    ingest_openaq,
    ingest_traffic,
    ingest_transport,
    ingest_weather,
    run_all_collectors,
)
from app.models.entities import (
    AirQualityObservation,
    DataSource,
    GeographicLocation,
    IngestionLog,
    ReportHistory,
    TrafficObservation,
    TransportObservation,
    TransportRoute,
    UrbanAlert,
    UrbanIncident,
    WeatherObservation,
)
from app.reporting.mis_generator import REPORT_TYPES, build_report_data, export_report
from app.schemas.api_schemas import AlertStatusUpdate, IngestionTriggerRequest
from app.services.alert_engine import evaluate_alerts
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/v1", tags=["CityPulse API"])


def _latest_per_location(db: Session, model):
    sub = (
        db.query(model.location_id, func.max(model.observed_at).label("max_ts"))
        .group_by(model.location_id)
        .subquery()
    )
    return (
        db.query(model, GeographicLocation)
        .join(sub, (model.location_id == sub.c.location_id) & (model.observed_at == sub.c.max_ts))
        .join(GeographicLocation, model.location_id == GeographicLocation.id)
        .all()
    )


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    return {
        "status": "healthy",
        "service": "CityPulse Urban Intelligence API",
        "city": "Mumbai, Maharashtra, India",
        "websocket_clients": ws_manager.client_count,
        "locations_count": db.query(GeographicLocation).count(),
        "sources_count": db.query(DataSource).count(),
        "timestamp_utc": to_iso_utc(utc_now()),
        "timestamp_ist": to_iso_ist(utc_now()),
    }


@router.get("/dashboard/overview")
def dashboard_overview(db: Session = Depends(get_db)):
    latest_w = _latest_per_location(db, WeatherObservation)
    latest_aq = _latest_per_location(db, AirQualityObservation)
    latest_tr = _latest_per_location(db, TrafficObservation)

    avg_temp = round(sum(w.temperature_c for w, _ in latest_w if w.temperature_c is not None) / max(len(latest_w), 1), 1) if latest_w else None
    avg_hum = round(sum(w.humidity_pct for w, _ in latest_w if w.humidity_pct is not None) / max(len(latest_w), 1), 1) if latest_w else None
    total_rain = round(sum(w.rainfall_mm or 0 for w, _ in latest_w), 1) if latest_w else 0.0
    avg_wind = round(sum(w.wind_speed_kmh for w, _ in latest_w if w.wind_speed_kmh is not None) / max(len(latest_w), 1), 1) if latest_w else None

    aqi_vals = [a.aqi_value for a, _ in latest_aq if a.aqi_value is not None]
    pm25_vals = [a.pm2_5 for a, _ in latest_aq if a.pm2_5 is not None]
    avg_aqi = round(sum(aqi_vals) / len(aqi_vals), 0) if aqi_vals else None
    avg_pm25 = round(sum(pm25_vals) / len(pm25_vals), 1) if pm25_vals else None

    avg_cong = round(sum(t.congestion_index for t, _ in latest_tr) / len(latest_tr), 1) if latest_tr else None
    avg_speed = round(sum(t.avg_speed_kmh for t, _ in latest_tr) / len(latest_tr), 1) if latest_tr else None

    active_alerts = db.query(UrbanAlert).filter(UrbanAlert.status.in_(["active", "acknowledged"])).count()
    critical_alerts = db.query(UrbanAlert).filter_by(status="active", severity="critical").count()

    sources = db.query(DataSource).all()
    connected_sources = sum(1 for s in sources if s.status in ("connected", "simulation_fallback"))
    live_sources = sum(1 for s in sources if s.status == "connected" and s.data_classification == "live_api")
    last_ingested = max((s.last_successful_update for s in sources if s.last_successful_update), default=None)

    # Hourly trend for last 24h (IST labels)
    cutoff = utc_now() - timedelta(hours=24)
    tr_rows = db.query(TrafficObservation.observed_at, TrafficObservation.congestion_index, TrafficObservation.avg_speed_kmh).filter(TrafficObservation.observed_at >= cutoff).all()
    aq_rows = db.query(AirQualityObservation.observed_at, AirQualityObservation.pm2_5, AirQualityObservation.aqi_value).filter(AirQualityObservation.observed_at >= cutoff).all()

    buckets: Dict[str, Dict[str, Any]] = {}
    for ts, c, spd in tr_rows:
        dt = ts.replace(minute=0, second=0, microsecond=0)
        key = to_iso_utc(dt)
        b = buckets.setdefault(key, {"label": dt.astimezone(IST).strftime("%H:%M"), "ts": key, "cong": [], "spd": [], "pm25": [], "aqi": []})
        b["cong"].append(c)
        b["spd"].append(spd)
    for ts, pm, aq in aq_rows:
        dt = ts.replace(minute=0, second=0, microsecond=0)
        key = to_iso_utc(dt)
        b = buckets.setdefault(key, {"label": dt.astimezone(IST).strftime("%H:%M"), "ts": key, "cong": [], "spd": [], "pm25": [], "aqi": []})
        if pm is not None: b["pm25"].append(pm)
        if aq is not None: b["aqi"].append(aq)

    trend = []
    for k in sorted(buckets.keys()):
        b = buckets[k]
        trend.append({
            "label": b["label"],
            "timestamp_utc": b["ts"],
            "congestion": round(sum(b["cong"]) / len(b["cong"]), 1) if b["cong"] else None,
            "speed": round(sum(b["spd"]) / len(b["spd"]), 1) if b["spd"] else None,
            "pm25": round(sum(b["pm25"]) / len(b["pm25"]), 1) if b["pm25"] else None,
            "aqi": round(sum(b["aqi"]) / len(b["aqi"]), 0) if b["aqi"] else None,
        })

    recent_alerts = (
        db.query(UrbanAlert, GeographicLocation.name)
        .outerjoin(GeographicLocation, UrbanAlert.location_id == GeographicLocation.id)
        .order_by(UrbanAlert.detected_at.desc())
        .limit(6)
        .all()
    )

    # Transit summary
    routes_count = db.query(TransportRoute).filter_by(is_active=True).count()
    sub_tp = db.query(TransportObservation.route_id, func.max(TransportObservation.observed_at).label("max_ts")).group_by(TransportObservation.route_id).subquery()
    latest_tp = db.query(TransportObservation).join(sub_tp, (TransportObservation.route_id == sub_tp.c.route_id) & (TransportObservation.observed_at == sub_tp.c.max_ts)).all()
    avg_delay = round(sum(o.avg_delay_min for o in latest_tp) / len(latest_tp), 1) if latest_tp else 0.0

    return {
        "city": "Mumbai, Maharashtra, India",
        "kpis": {
            "temperature_c": avg_temp,
            "humidity_pct": avg_hum,
            "rainfall_mm": total_rain,
            "wind_speed_kmh": avg_wind,
            "weather_condition": latest_w[0][0].condition if latest_w else "N/A",
            "weather_classification": latest_w[0][0].data_classification if latest_w else "unavailable",
            "aqi_value": avg_aqi,
            "pm2_5": avg_pm25,
            "aq_classification": latest_aq[0][0].data_classification if latest_aq else "unavailable",
            "congestion_index": avg_cong,
            "avg_speed_kmh": avg_speed,
            "traffic_classification": latest_tr[0][0].data_classification if latest_tr else "unavailable",
            "active_alerts": active_alerts,
            "critical_alerts": critical_alerts,
            "transit_routes": routes_count,
            "transit_avg_delay_min": avg_delay,
            "sources_total": len(sources),
            "sources_connected": connected_sources,
            "sources_live_api": live_sources,
        },
        "last_ingestion_utc": to_iso_utc(last_ingested),
        "last_ingestion_ist": to_iso_ist(last_ingested),
        "trend_24h": trend[-24:],
        "recent_alerts": [
            {
                "id": a.id,
                "alert_code": a.alert_code,
                "category": a.category,
                "location_name": loc_name or "Citywide",
                "severity": a.severity,
                "title": a.title,
                "status": a.status,
                "data_classification": a.data_classification,
                "detected_at_ist": to_iso_ist(a.detected_at),
            }
            for a, loc_name in recent_alerts
        ],
    }


@router.get("/locations")
def get_locations(db: Session = Depends(get_db)):
    locs = db.query(GeographicLocation).filter_by(is_active=True).all()
    latest_w = {loc.id: w for w, loc in _latest_per_location(db, WeatherObservation)}
    latest_aq = {loc.id: a for a, loc in _latest_per_location(db, AirQualityObservation)}
    latest_tr = {loc.id: t for t, loc in _latest_per_location(db, TrafficObservation)}
    incidents = db.query(UrbanIncident).filter_by(status="active").all()

    return {
        "locations": [
            {
                "id": loc.id,
                "code": loc.code,
                "name": loc.name,
                "zone": loc.zone,
                "location_type": loc.location_type,
                "latitude": loc.latitude,
                "longitude": loc.longitude,
                "corridor_name": loc.corridor_name,
                "population_density_note": loc.population_density_note,
                "weather": {
                    "temperature_c": latest_w[loc.id].temperature_c,
                    "humidity_pct": latest_w[loc.id].humidity_pct,
                    "condition": latest_w[loc.id].condition,
                    "classification": latest_w[loc.id].data_classification,
                } if loc.id in latest_w else None,
                "air_quality": {
                    "aqi_value": latest_aq[loc.id].aqi_value,
                    "pm2_5": latest_aq[loc.id].pm2_5,
                    "pm10": latest_aq[loc.id].pm10,
                    "category": latest_aq[loc.id].category,
                    "classification": latest_aq[loc.id].data_classification,
                } if loc.id in latest_aq else None,
                "traffic": {
                    "congestion_index": latest_tr[loc.id].congestion_index,
                    "avg_speed_kmh": latest_tr[loc.id].avg_speed_kmh,
                    "condition": latest_tr[loc.id].condition,
                    "classification": latest_tr[loc.id].data_classification,
                } if loc.id in latest_tr else None,
            }
            for loc in locs
        ],
        "incidents": [
            {
                "id": inc.id,
                "external_id": inc.external_id,
                "category": inc.category,
                "title": inc.title,
                "description": inc.description,
                "severity": inc.severity,
                "latitude": inc.latitude,
                "longitude": inc.longitude,
                "reported_at_ist": to_iso_ist(inc.reported_at),
                "data_classification": inc.data_classification,
            }
            for inc in incidents
        ],
    }


@router.get("/traffic")
def get_traffic(
    zone: Optional[str] = None,
    condition: Optional[str] = None,
    hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    latest = _latest_per_location(db, TrafficObservation)
    corridors = []
    for t, loc in latest:
        if zone and zone != "All" and loc.zone != zone:
            continue
        if condition and condition != "All" and t.condition != condition:
            continue
        corridors.append({
            "location_id": loc.id,
            "location_name": loc.name,
            "zone": loc.zone,
            "latitude": loc.latitude,
            "longitude": loc.longitude,
            "road_segment": t.road_segment,
            "avg_speed_kmh": t.avg_speed_kmh,
            "free_flow_speed_kmh": t.free_flow_speed_kmh,
            "congestion_index": t.congestion_index,
            "travel_time_min": t.travel_time_min,
            "free_flow_time_min": t.free_flow_time_min,
            "delay_min": t.delay_min,
            "traffic_intensity": t.traffic_intensity,
            "condition": t.condition,
            "data_classification": t.data_classification,
            "observed_at_ist": to_iso_ist(t.observed_at),
        })
    corridors.sort(key=lambda x: x["congestion_index"], reverse=True)

    cutoff = utc_now() - timedelta(hours=hours)
    hist_rows = (
        db.query(TrafficObservation.observed_at, TrafficObservation.congestion_index, TrafficObservation.avg_speed_kmh)
        .filter(TrafficObservation.observed_at >= cutoff)
        .all()
    )
    hourly: Dict[str, Dict[str, list]] = {}
    for ts, c, spd in hist_rows:
        dt = ts.replace(minute=0, second=0, microsecond=0)
        key = dt.astimezone(IST).strftime("%d %b %H:%M")
        hourly.setdefault(key, {"c": [], "s": [], "sort": [dt.timestamp()]})
        hourly[key]["c"].append(c)
        hourly[key]["s"].append(spd)

    trend = [
        {
            "label": k,
            "congestion_index": round(sum(v["c"]) / len(v["c"]), 1),
            "avg_speed_kmh": round(sum(v["s"]) / len(v["s"]), 1),
        }
        for k, v in sorted(hourly.items(), key=lambda x: x[1]["sort"][0])
    ]

    return {"corridors": corridors, "trend": trend[-48:], "classification": corridors[0]["data_classification"] if corridors else "unavailable"}


@router.get("/environment")
def get_environment(hours: int = Query(24, ge=1, le=168), db: Session = Depends(get_db)):
    latest_aq = _latest_per_location(db, AirQualityObservation)
    latest_w = {loc.id: w for w, loc in _latest_per_location(db, WeatherObservation)}

    stations = []
    for aq, loc in latest_aq:
        w = latest_w.get(loc.id)
        stations.append({
            "location_id": loc.id,
            "location_name": loc.name,
            "zone": loc.zone,
            "latitude": loc.latitude,
            "longitude": loc.longitude,
            "aqi_value": aq.aqi_value,
            "aqi_standard": aq.aqi_standard,
            "aqi_is_direct": aq.aqi_is_direct,
            "cpcb_aqi_estimate": aq.cpcb_aqi_estimate,
            "category": aq.category,
            "pm2_5": aq.pm2_5,
            "pm10": aq.pm10,
            "no2": aq.no2,
            "ozone": aq.ozone,
            "so2": aq.so2,
            "co": aq.co,
            "aq_classification": aq.data_classification,
            "temperature_c": w.temperature_c if w else None,
            "humidity_pct": w.humidity_pct if w else None,
            "rainfall_mm": w.rainfall_mm if w else None,
            "wind_speed_kmh": w.wind_speed_kmh if w else None,
            "condition": w.condition if w else None,
            "weather_classification": w.data_classification if w else None,
            "observed_at_ist": to_iso_ist(aq.observed_at),
        })

    cutoff = utc_now() - timedelta(hours=hours)
    aq_rows = db.query(AirQualityObservation.observed_at, AirQualityObservation.pm2_5, AirQualityObservation.pm10, AirQualityObservation.no2, AirQualityObservation.ozone).filter(AirQualityObservation.observed_at >= cutoff).all()
    buckets: Dict[str, Dict[str, Any]] = {}
    for ts, p25, p10, no2, o3 in aq_rows:
        dt = ts.replace(minute=0, second=0, microsecond=0)
        key = dt.astimezone(IST).strftime("%d %b %H:%M")
        b = buckets.setdefault(key, {"p25": [], "p10": [], "no2": [], "o3": [], "sort": dt.timestamp()})
        if p25 is not None: b["p25"].append(p25)
        if p10 is not None: b["p10"].append(p10)
        if no2 is not None: b["no2"].append(no2)
        if o3 is not None: b["o3"].append(o3)

    trend = [
        {
            "label": k,
            "pm2_5": round(sum(v["p25"]) / len(v["p25"]), 1) if v["p25"] else None,
            "pm10": round(sum(v["p10"]) / len(v["p10"]), 1) if v["p10"] else None,
            "no2": round(sum(v["no2"]) / len(v["no2"]), 1) if v["no2"] else None,
            "ozone": round(sum(v["o3"]) / len(v["o3"]), 1) if v["o3"] else None,
        }
        for k, v in sorted(buckets.items(), key=lambda x: x[1]["sort"])
    ]
    return {"stations": stations, "trend": trend[-48:]}


@router.get("/mobility")
def get_mobility(mode: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(TransportRoute).filter_by(is_active=True)
    if mode and mode != "All":
        q = q.filter_by(mode=mode)
    routes = q.all()

    sub = db.query(TransportObservation.route_id, func.max(TransportObservation.observed_at).label("max_ts")).group_by(TransportObservation.route_id).subquery()
    latest = {
        o.route_id: o
        for o in db.query(TransportObservation).join(sub, (TransportObservation.route_id == sub.c.route_id) & (TransportObservation.observed_at == sub.c.max_ts)).all()
    }

    items = []
    for rt in routes:
        obs = latest.get(rt.id)
        items.append({
            "id": rt.id,
            "route_code": rt.route_code,
            "name": rt.name,
            "operator": rt.operator,
            "mode": rt.mode,
            "origin": rt.origin,
            "destination": rt.destination,
            "distance_km": rt.distance_km,
            "scheduled_headway_min": rt.scheduled_headway_min,
            "is_static_schedule": True,
            "origin_lat": rt.origin_lat,
            "origin_lng": rt.origin_lng,
            "dest_lat": rt.dest_lat,
            "dest_lng": rt.dest_lng,
            "active_vehicles": obs.active_vehicles if obs else 0,
            "avg_delay_min": obs.avg_delay_min if obs else 0.0,
            "occupancy_pct": obs.occupancy_pct if obs else 0.0,
            "service_status": obs.service_status if obs else "Scheduled",
            "data_classification": obs.data_classification if obs else "official_historical",
            "observed_at_ist": to_iso_ist(obs.observed_at) if obs else None,
        })

    return {
        "routes": items,
        "note": "Route geometry, operators, and headways reflect official static schedules; live vehicle positions/delays are labelled simulated until GTFS-Realtime feeds are connected.",
    }


@router.get("/alerts")
def get_alerts(
    status: Optional[str] = None,
    severity: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(UrbanAlert, GeographicLocation.name).outerjoin(GeographicLocation, UrbanAlert.location_id == GeographicLocation.id)
    if status and status != "All":
        q = q.filter(UrbanAlert.status == status)
    if severity and severity != "All":
        q = q.filter(UrbanAlert.severity == severity)
    if category and category != "All":
        q = q.filter(UrbanAlert.category == category)

    rows = q.order_by(UrbanAlert.detected_at.desc()).limit(150).all()
    return {
        "alerts": [
            {
                "id": a.id,
                "alert_code": a.alert_code,
                "category": a.category,
                "location_name": loc_name or "Citywide",
                "severity": a.severity,
                "title": a.title,
                "description": a.description,
                "source": a.source,
                "metric_name": a.metric_name,
                "metric_value": a.metric_value,
                "threshold_value": a.threshold_value,
                "data_classification": a.data_classification,
                "status": a.status,
                "detected_at_ist": to_iso_ist(a.detected_at),
                "acknowledged_at_ist": to_iso_ist(a.acknowledged_at),
                "resolved_at_ist": to_iso_ist(a.resolved_at),
                "resolution_note": a.resolution_note,
            }
            for a, loc_name in rows
        ],
        "counts": {
            "active": db.query(UrbanAlert).filter_by(status="active").count(),
            "acknowledged": db.query(UrbanAlert).filter_by(status="acknowledged").count(),
            "resolved": db.query(UrbanAlert).filter_by(status="resolved").count(),
        },
    }


@router.patch("/alerts/{alert_id}")
async def update_alert_status(alert_id: int, payload: AlertStatusUpdate, db: Session = Depends(get_db)):
    alert = db.query(UrbanAlert).filter_by(id=alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = payload.status
    if payload.status == "acknowledged":
        alert.acknowledged_at = utc_now()
    elif payload.status == "resolved":
        alert.resolved_at = utc_now()
        inc = db.query(UrbanIncident).filter_by(external_id=f"INC-{alert.alert_code}").first()
        if inc:
            inc.status = "resolved"
            inc.resolved_at = alert.resolved_at
    if payload.resolution_note is not None:
        alert.resolution_note = payload.resolution_note
    db.commit()
    await ws_manager.broadcast("alert_updated", {"id": alert.id, "alert_code": alert.alert_code, "status": alert.status})
    return {"status": "ok", "alert_code": alert.alert_code, "new_status": alert.status}


@router.get("/analytics/overview")
def get_ai_analytics(days: int = Query(7, ge=1, le=30), db: Session = Depends(get_db)):
    return {
        "correlations": compute_weather_pollution_correlation(db, days=days),
        "clustering": compute_traffic_clustering(db, days=days),
        "anomalies": detect_anomalies(db, days=days),
        "forecasts": generate_forecasts(db, horizon_hours=24),
    }


@router.get("/analytics/historical")
def get_historical(days: int = Query(7, ge=1, le=30), db: Session = Depends(get_db)):
    cutoff = utc_now() - timedelta(days=days)
    tr_rows = (
        db.query(TrafficObservation.observed_at, TrafficObservation.congestion_index, TrafficObservation.avg_speed_kmh, GeographicLocation.name)
        .join(GeographicLocation, TrafficObservation.location_id == GeographicLocation.id)
        .filter(TrafficObservation.observed_at >= cutoff)
        .all()
    )
    aq_rows = (
        db.query(AirQualityObservation.observed_at, AirQualityObservation.pm2_5, AirQualityObservation.aqi_value, GeographicLocation.name)
        .join(GeographicLocation, AirQualityObservation.location_id == GeographicLocation.id)
        .filter(AirQualityObservation.observed_at >= cutoff)
        .all()
    )

    # Time-of-day profile (0-23 IST)
    tod: Dict[int, Dict[str, list]] = {h: {"cong": [], "pm25": []} for h in range(24)}
    loc_comp: Dict[str, Dict[str, list]] = {}
    for ts, c, spd, name in tr_rows:
        h = ts.astimezone(IST).hour
        tod[h]["cong"].append(c)
        loc_comp.setdefault(name, {"cong": [], "pm25": []})["cong"].append(c)
    for ts, pm, aq, name in aq_rows:
        if pm is not None:
            h = ts.astimezone(IST).hour
            tod[h]["pm25"].append(pm)
            loc_comp.setdefault(name, {"cong": [], "pm25": []})["pm25"].append(pm)

    time_of_day = [
        {
            "hour": f"{h:02d}:00",
            "avg_congestion": round(sum(v["cong"]) / len(v["cong"]), 1) if v["cong"] else 0.0,
            "avg_pm25": round(sum(v["pm25"]) / len(v["pm25"]), 1) if v["pm25"] else 0.0,
        }
        for h, v in sorted(tod.items())
    ]

    location_comparison = [
        {
            "location": name,
            "avg_congestion": round(sum(v["cong"]) / len(v["cong"]), 1) if v["cong"] else 0.0,
            "avg_pm25": round(sum(v["pm25"]) / len(v["pm25"]), 1) if v["pm25"] else 0.0,
        }
        for name, v in sorted(loc_comp.items())
    ]

    return {
        "days": days,
        "time_of_day": time_of_day,
        "location_comparison": location_comparison,
        "total_traffic_records": len(tr_rows),
        "total_aq_records": len(aq_rows),
    }


@router.get("/reports/types")
def list_report_types(db: Session = Depends(get_db)):
    hist = db.query(ReportHistory).order_by(ReportHistory.created_at.desc()).limit(20).all()
    return {
        "types": [{"key": k, "title": v} for k, v in REPORT_TYPES.items()],
        "history": [
            {
                "id": h.id,
                "report_type": h.report_type,
                "title": h.title,
                "format": h.format,
                "file_name": h.file_name,
                "row_count": h.row_count,
                "created_at_ist": to_iso_ist(h.created_at),
            }
            for h in hist
        ],
    }


@router.get("/reports/preview/{report_type}")
def preview_report(report_type: str, days: int = Query(7, ge=1, le=90), db: Session = Depends(get_db)):
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=404, detail="Unknown report type")
    data = build_report_data(db, report_type, days)
    return {
        "report_type": data["report_type"],
        "title": data["title"],
        "generated_at_ist": data["generated_at_ist"],
        "kpis": data["kpis"],
        "headers": data["headers"],
        "rows": data["rows"][:25],
        "total_rows": len(data["rows"]),
        "observations": data["observations"],
        "recommendations": data["recommendations"],
    }


@router.get("/reports/export/{report_type}")
def download_report(
    report_type: str,
    format: str = Query("csv", pattern="^(csv|xlsx|pdf|json)$"),
    days: int = Query(7, ge=1, le=90),
    db: Session = Depends(get_db),
):
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=404, detail="Unknown report type")
    content, file_name, media_type = export_report(db, report_type, fmt=format, days=days)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


@router.get("/sources")
def get_data_sources(db: Session = Depends(get_db)):
    sources = db.query(DataSource).order_by(DataSource.id).all()
    logs = (
        db.query(IngestionLog, DataSource.name)
        .join(DataSource, IngestionLog.source_id == DataSource.id)
        .order_by(IngestionLog.started_at.desc())
        .limit(30)
        .all()
    )
    return {
        "sources": [
            {
                "id": s.id,
                "key": s.key,
                "name": s.name,
                "category": s.category,
                "provider_url": s.provider_url,
                "docs_url": s.docs_url,
                "requires_api_key": s.requires_api_key,
                "api_key_configured": s.api_key_configured,
                "data_classification": s.data_classification,
                "status": s.status,
                "update_frequency_minutes": s.update_frequency_minutes,
                "last_successful_update_ist": to_iso_ist(s.last_successful_update),
                "last_attempted_update_ist": to_iso_ist(s.last_attempted_update),
                "last_error": s.last_error,
                "notes": s.notes,
            }
            for s in sources
        ],
        "logs": [
            {
                "id": l.id,
                "source_name": name,
                "status": l.status,
                "data_classification": l.data_classification,
                "records_fetched": l.records_fetched,
                "records_inserted": l.records_inserted,
                "records_duplicate": l.records_duplicate,
                "records_rejected": l.records_rejected,
                "duration_ms": l.duration_ms,
                "error_message": l.error_message,
                "started_at_ist": to_iso_ist(l.started_at),
            }
            for l, name in logs
        ],
    }


@router.post("/ingestion/run")
async def trigger_ingestion(payload: IngestionTriggerRequest, db: Session = Depends(get_db)):
    if payload.include_bootstrap:
        bootstrap_historical_data(db, hours=48)
    if payload.source_key == "open_meteo_weather":
        res = await ingest_weather(db)
    elif payload.source_key == "open_meteo_aq":
        res = await ingest_air_quality(db)
    elif payload.source_key == "openaq_v3":
        res = await ingest_openaq(db)
    elif payload.source_key == "tomtom_traffic":
        res = await ingest_traffic(db)
    elif payload.source_key == "mumbai_transit_gtfs":
        res = await ingest_transport(db)
    else:
        res = await run_all_collectors(db)
    new_alerts = evaluate_alerts(db)
    await ws_manager.broadcast("ingestion_update", {"trigger": "manual", "result": res, "new_alerts": len(new_alerts)})
    return {"status": "ok", "results": res, "new_alerts": len(new_alerts)}
