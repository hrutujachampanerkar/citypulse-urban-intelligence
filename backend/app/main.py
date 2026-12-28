import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import get_settings
from app.core.utils import setup_logging
from app.database.seeder import seed_reference_data
from app.database.session import SessionLocal, init_db
from app.ingestion.collectors import bootstrap_historical_data, run_all_collectors
from app.ingestion.scheduler import start_scheduler, stop_scheduler
from app.websocket.manager import ws_manager

logger = setup_logging()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s (%s, %s)", settings.APP_NAME, settings.APP_VERSION, settings.CITY_NAME, settings.CITY_REGION)
    init_db()
    db = SessionLocal()
    try:
        counts = seed_reference_data(db)
        logger.info("Seeded reference data: %s", counts)
        boot = bootstrap_historical_data(db, hours=48)
        logger.info("Historical baseline check: %s", boot)
        # Attempt initial live collection without blocking startup if offline
        try:
            res = await asyncio.wait_for(run_all_collectors(db, past_hours=6), timeout=25)
            logger.info("Initial ingestion completed: %s", res)
        except Exception as exc:
            logger.warning("Initial ingestion skipped/partial (running with existing DB data): %s", exc)
    finally:
        db.close()

    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Real-Time Urban Intelligence & Smart City Analytics Platform (Mumbai)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "city": f"{settings.CITY_NAME}, {settings.CITY_REGION}",
        "docs": "/docs",
        "health": "/api/v1/health",
    }


@app.websocket("/ws/citypulse")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        await websocket.send_json({"event": "connected", "message": "CityPulse real-time stream connected"})
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)
