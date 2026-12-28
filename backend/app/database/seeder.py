from app.database.session import SessionLocal
from app.database.seed_data import (
    DATA_SOURCES_SEED,
    MUMBAI_LOCATIONS,
    MUMBAI_TRANSPORT_ROUTES,
)
from app.models.entities import DataSource, GeographicLocation, TransportRoute
from app.core.config import get_settings


def seed_reference_data(db=None) -> dict:
    """Idempotently seed Mumbai locations, data source registry, and static transit routes."""
    own_session = db is None
    if own_session:
        db = SessionLocal()
    settings = get_settings()
    counts = {"locations": 0, "sources": 0, "routes": 0}
    try:
        for loc in MUMBAI_LOCATIONS:
            existing = db.query(GeographicLocation).filter_by(code=loc["code"]).first()
            if not existing:
                db.add(GeographicLocation(**loc))
                counts["locations"] += 1

        for src in DATA_SOURCES_SEED:
            existing = db.query(DataSource).filter_by(key=src["key"]).first()
            configured = True
            if src["key"] == "openaq_v3":
                configured = bool(settings.OPENAQ_API_KEY)
            elif src["key"] == "tomtom_traffic":
                configured = bool(settings.TOMTOM_API_KEY)

            if not existing:
                status = "connected" if (not src["requires_api_key"] or configured) else "awaiting_key"
                if src["key"] == "tomtom_traffic" and not configured and settings.ENABLE_SIMULATION_FALLBACK:
                    status = "simulation_fallback"
                db.add(DataSource(
                    **src,
                    api_key_configured=configured,
                    status=status,
                ))
                counts["sources"] += 1
            else:
                existing.api_key_configured = configured

        for route in MUMBAI_TRANSPORT_ROUTES:
            existing = db.query(TransportRoute).filter_by(route_code=route["route_code"]).first()
            if not existing:
                db.add(TransportRoute(
                    **route,
                    is_static_schedule=True,
                    data_classification="official_historical",
                ))
                counts["routes"] += 1

        db.commit()
        return counts
    finally:
        if own_session:
            db.close()
