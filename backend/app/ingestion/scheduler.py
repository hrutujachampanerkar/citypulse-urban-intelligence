import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.core.config import get_settings
from app.core.utils import setup_logging
from app.database.session import SessionLocal
from app.ingestion.collectors import (
    ingest_air_quality,
    ingest_traffic,
    ingest_transport,
    ingest_weather,
)
from app.services.alert_engine import evaluate_alerts
from app.websocket.manager import ws_manager

logger = setup_logging()
settings = get_settings()
scheduler = AsyncIOScheduler()


async def _job_wrapper(coro_fn, label: str):
    db = SessionLocal()
    try:
        res = await coro_fn(db)
        alerts = evaluate_alerts(db)
        await ws_manager.broadcast("ingestion_update", {"collector": label, "result": res, "new_alerts": len(alerts)})
    except Exception as exc:
        logger.error("Scheduled job %s failed: %s", label, exc)
    finally:
        db.close()


def start_scheduler() -> None:
    if not settings.ENABLE_SCHEDULER:
        logger.info("Background ingestion scheduler disabled via config.")
        return
    if scheduler.running:
        return

    scheduler.add_job(
        _job_wrapper, "interval", minutes=settings.WEATHER_INTERVAL_MINUTES,
        args=[ingest_weather, "weather"], id="weather_job", replace_existing=True,
    )
    scheduler.add_job(
        _job_wrapper, "interval", minutes=settings.AIR_QUALITY_INTERVAL_MINUTES,
        args=[ingest_air_quality, "air_quality"], id="aq_job", replace_existing=True,
    )
    scheduler.add_job(
        _job_wrapper, "interval", minutes=settings.TRAFFIC_INTERVAL_MINUTES,
        args=[ingest_traffic, "traffic"], id="traffic_job", replace_existing=True,
    )
    scheduler.add_job(
        _job_wrapper, "interval", minutes=settings.TRANSPORT_INTERVAL_MINUTES,
        args=[ingest_transport, "transport"], id="transport_job", replace_existing=True,
    )
    scheduler.start()
    logger.info("CityPulse ingestion scheduler started.")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("CityPulse ingestion scheduler stopped.")
