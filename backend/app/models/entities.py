from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def _utcnow():
    return datetime.now(timezone.utc)


class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    category = Column(String(40), nullable=False, index=True)  # weather, air_quality, traffic, transport, incidents
    provider_url = Column(String(255), nullable=False)
    docs_url = Column(String(255), nullable=True)
    requires_api_key = Column(Boolean, default=False)
    api_key_configured = Column(Boolean, default=False)
    data_classification = Column(String(32), nullable=False)  # live_api, official_historical, simulated, derived
    status = Column(String(32), default="pending", index=True)  # connected, degraded, unavailable, awaiting_key, simulation_fallback
    update_frequency_minutes = Column(Integer, default=15)
    last_successful_update = Column(DateTime(timezone=True), nullable=True)
    last_attempted_update = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    is_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)

    logs = relationship("IngestionLog", back_populates="source", cascade="all, delete-orphan")


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False, index=True)
    status = Column(String(24), nullable=False)  # success, partial, failed, skipped
    data_classification = Column(String(32), nullable=False)
    records_fetched = Column(Integer, default=0)
    records_inserted = Column(Integer, default=0)
    records_duplicate = Column(Integer, default=0)
    records_rejected = Column(Integer, default=0)
    duration_ms = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), default=_utcnow, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    source = relationship("DataSource", back_populates="logs")


class GeographicLocation(Base):
    __tablename__ = "geographic_locations"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    zone = Column(String(64), nullable=False)  # South Mumbai, Western Suburbs, Central Suburbs, Harbour
    location_type = Column(String(40), nullable=False)  # monitoring_station, corridor, transit_hub
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    elevation_m = Column(Float, nullable=True)
    corridor_name = Column(String(120), nullable=True)
    free_flow_speed_kmh = Column(Float, default=45.0)
    population_density_note = Column(String(120), nullable=True)
    is_active = Column(Boolean, default=True)


class WeatherObservation(Base):
    __tablename__ = "weather_observations"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False, index=True)
    location_id = Column(Integer, ForeignKey("geographic_locations.id"), nullable=False, index=True)
    temperature_c = Column(Float, nullable=True)
    feels_like_c = Column(Float, nullable=True)
    humidity_pct = Column(Float, nullable=True)
    rainfall_mm = Column(Float, nullable=True)
    wind_speed_kmh = Column(Float, nullable=True)
    wind_direction_deg = Column(Float, nullable=True)
    pressure_hpa = Column(Float, nullable=True)
    cloud_cover_pct = Column(Float, nullable=True)
    weather_code = Column(Integer, nullable=True)
    condition = Column(String(64), nullable=True)
    data_classification = Column(String(32), nullable=False, default="live_api")
    observed_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ingested_at = Column(DateTime(timezone=True), default=_utcnow)

    location = relationship("GeographicLocation")
    source = relationship("DataSource")

    __table_args__ = (
        UniqueConstraint("source_id", "location_id", "observed_at", name="uq_weather_obs"),
        Index("ix_weather_loc_time", "location_id", "observed_at"),
    )


class AirQualityObservation(Base):
    __tablename__ = "air_quality_observations"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False, index=True)
    location_id = Column(Integer, ForeignKey("geographic_locations.id"), nullable=False, index=True)
    aqi_value = Column(Float, nullable=True)
    aqi_standard = Column(String(48), nullable=False, default="US EPA")
    aqi_is_direct = Column(Boolean, default=True)
    cpcb_aqi_estimate = Column(Float, nullable=True)
    category = Column(String(32), nullable=True)
    pm2_5 = Column(Float, nullable=True)
    pm10 = Column(Float, nullable=True)
    no2 = Column(Float, nullable=True)
    ozone = Column(Float, nullable=True)
    so2 = Column(Float, nullable=True)
    co = Column(Float, nullable=True)
    data_classification = Column(String(32), nullable=False, default="live_api")
    observed_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ingested_at = Column(DateTime(timezone=True), default=_utcnow)

    location = relationship("GeographicLocation")
    source = relationship("DataSource")

    __table_args__ = (
        UniqueConstraint("source_id", "location_id", "observed_at", name="uq_aq_obs"),
        Index("ix_aq_loc_time", "location_id", "observed_at"),
    )


class TrafficObservation(Base):
    __tablename__ = "traffic_observations"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False, index=True)
    location_id = Column(Integer, ForeignKey("geographic_locations.id"), nullable=False, index=True)
    road_segment = Column(String(120), nullable=False)
    avg_speed_kmh = Column(Float, nullable=False)
    free_flow_speed_kmh = Column(Float, nullable=False)
    congestion_index = Column(Float, nullable=False)  # 0 (free) to 100 (gridlock)
    travel_time_min = Column(Float, nullable=False)
    free_flow_time_min = Column(Float, nullable=False)
    delay_min = Column(Float, nullable=False, default=0.0)
    traffic_intensity = Column(Float, nullable=True)  # vehicles/hr estimate
    condition = Column(String(32), nullable=False)  # Smooth, Moderate, Heavy, Severe
    data_classification = Column(String(32), nullable=False, default="simulated")
    observed_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ingested_at = Column(DateTime(timezone=True), default=_utcnow)

    location = relationship("GeographicLocation")
    source = relationship("DataSource")

    __table_args__ = (
        UniqueConstraint("source_id", "location_id", "observed_at", name="uq_traffic_obs"),
        Index("ix_traffic_loc_time", "location_id", "observed_at"),
    )


class TransportRoute(Base):
    __tablename__ = "transport_routes"

    id = Column(Integer, primary_key=True, index=True)
    route_code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(140), nullable=False)
    operator = Column(String(64), nullable=False)  # BEST, Mumbai Metro, Western Railway, Central Railway
    mode = Column(String(32), nullable=False)  # Bus, Metro, Suburban Rail
    origin = Column(String(100), nullable=False)
    destination = Column(String(100), nullable=False)
    distance_km = Column(Float, nullable=True)
    scheduled_headway_min = Column(Integer, default=10)
    is_static_schedule = Column(Boolean, default=True)
    origin_lat = Column(Float, nullable=True)
    origin_lng = Column(Float, nullable=True)
    dest_lat = Column(Float, nullable=True)
    dest_lng = Column(Float, nullable=True)
    data_classification = Column(String(32), default="official_historical")
    is_active = Column(Boolean, default=True)


class TransportObservation(Base):
    __tablename__ = "transport_observations"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False, index=True)
    route_id = Column(Integer, ForeignKey("transport_routes.id"), nullable=False, index=True)
    active_vehicles = Column(Integer, default=0)
    avg_delay_min = Column(Float, default=0.0)
    occupancy_pct = Column(Float, nullable=True)
    service_status = Column(String(32), default="On Time")  # On Time, Minor Delay, Disrupted
    is_static_schedule = Column(Boolean, default=True)
    data_classification = Column(String(32), nullable=False, default="simulated")
    observed_at = Column(DateTime(timezone=True), nullable=False, index=True)
    ingested_at = Column(DateTime(timezone=True), default=_utcnow)

    route = relationship("TransportRoute")
    source = relationship("DataSource")

    __table_args__ = (
        Index("ix_transport_route_time", "route_id", "observed_at"),
    )


class UrbanIncident(Base):
    __tablename__ = "urban_incidents"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String(64), unique=True, nullable=True, index=True)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=True)
    location_id = Column(Integer, ForeignKey("geographic_locations.id"), nullable=True, index=True)
    category = Column(String(48), nullable=False)  # Weather, Air Quality, Traffic, Infrastructure, Transit
    title = Column(String(160), nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String(24), nullable=False, index=True)  # low, medium, high, critical
    status = Column(String(24), default="active", index=True)  # active, resolved
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    data_classification = Column(String(32), nullable=False, default="derived")
    reported_at = Column(DateTime(timezone=True), default=_utcnow, index=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    location = relationship("GeographicLocation")


class UrbanAlert(Base):
    __tablename__ = "urban_alerts"

    id = Column(Integer, primary_key=True, index=True)
    alert_code = Column(String(32), unique=True, nullable=False, index=True)
    category = Column(String(48), nullable=False, index=True)
    location_id = Column(Integer, ForeignKey("geographic_locations.id"), nullable=True, index=True)
    severity = Column(String(24), nullable=False, index=True)  # info, warning, high, critical
    title = Column(String(160), nullable=False)
    description = Column(Text, nullable=False)
    source = Column(String(100), nullable=False)
    metric_name = Column(String(64), nullable=True)
    metric_value = Column(Float, nullable=True)
    threshold_value = Column(Float, nullable=True)
    data_classification = Column(String(32), default="derived")
    status = Column(String(24), default="active", index=True)  # active, acknowledged, resolved
    detected_at = Column(DateTime(timezone=True), default=_utcnow, index=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolution_note = Column(Text, nullable=True)

    location = relationship("GeographicLocation")


class AnalyticsResult(Base):
    __tablename__ = "analytics_results"

    id = Column(Integer, primary_key=True, index=True)
    analysis_type = Column(String(64), nullable=False, index=True)
    location_id = Column(Integer, ForeignKey("geographic_locations.id"), nullable=True)
    summary_json = Column(Text, nullable=False)
    metrics_json = Column(Text, nullable=True)
    data_classification = Column(String(32), default="derived")
    generated_at = Column(DateTime(timezone=True), default=_utcnow, index=True)


class ForecastResult(Base):
    __tablename__ = "forecast_results"

    id = Column(Integer, primary_key=True, index=True)
    metric_type = Column(String(48), nullable=False, index=True)  # traffic_congestion, pm2_5, temperature
    location_id = Column(Integer, ForeignKey("geographic_locations.id"), nullable=True)
    model_name = Column(String(80), nullable=False)
    horizon_hours = Column(Integer, default=24)
    model_metrics_json = Column(Text, nullable=False)
    forecast_points_json = Column(Text, nullable=False)
    limitations = Column(Text, nullable=True)
    data_classification = Column(String(32), default="derived")
    generated_at = Column(DateTime(timezone=True), default=_utcnow, index=True)


class ReportHistory(Base):
    __tablename__ = "report_history"

    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(String(64), nullable=False, index=True)
    title = Column(String(160), nullable=False)
    format = Column(String(16), nullable=False)  # csv, xlsx, pdf, json
    period_start = Column(DateTime(timezone=True), nullable=True)
    period_end = Column(DateTime(timezone=True), nullable=True)
    file_name = Column(String(180), nullable=False)
    row_count = Column(Integer, default=0)
    generated_by = Column(String(80), default="CityPulse MIS Engine")
    created_at = Column(DateTime(timezone=True), default=_utcnow, index=True)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(32), default="analyst")  # admin, analyst, viewer
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
