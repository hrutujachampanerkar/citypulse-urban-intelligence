import os
os.environ["DATABASE_URL"] = "sqlite:///./test_citypulse.db"
os.environ["ENABLE_SCHEDULER"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.analytics.engine import (
    compute_traffic_clustering,
    compute_weather_pollution_correlation,
    detect_anomalies,
    generate_forecasts,
)
from app.database.seeder import seed_reference_data
from app.database.session import Base, SessionLocal, engine
from app.ingestion.collectors import bootstrap_historical_data, compute_cpcb_aqi_from_pm, classify_traffic
from app.main import app
from app.reporting.mis_generator import export_report
from app.services.alert_engine import evaluate_alerts


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    seed_reference_data(db)
    bootstrap_historical_data(db, hours=48)
    evaluate_alerts(db)
    db.close()
    yield
    engine.dispose()
    if os.path.exists("test_citypulse.db"):
        os.remove("test_citypulse.db")


def test_seeding_is_idempotent():
    db = SessionLocal()
    counts = seed_reference_data(db)
    db.close()
    assert counts["locations"] == 0
    assert counts["sources"] == 0
    assert counts["routes"] == 0


def test_cpcb_aqi_calculation():
    assert compute_cpcb_aqi_from_pm(15.0, 40.0) == 40.0
    assert compute_cpcb_aqi_from_pm(60.0, 100.0) == 100.0
    assert compute_cpcb_aqi_from_pm(None, None) is None


def test_traffic_classification():
    assert classify_traffic(20) == "Smooth"
    assert classify_traffic(45) == "Moderate"
    assert classify_traffic(65) == "Heavy"
    assert classify_traffic(82) == "Severe"


def test_analytics_engine():
    db = SessionLocal()
    corr = compute_weather_pollution_correlation(db, days=7)
    clust = compute_traffic_clustering(db, days=7)
    anom = detect_anomalies(db, days=7)
    fcast = generate_forecasts(db, horizon_hours=12)
    db.close()

    assert corr["status"] == "ok"
    assert corr["sample_size"] >= 10
    assert clust["status"] == "ok"
    assert len(clust["clusters"]) >= 3
    assert anom["status"] == "ok"
    assert fcast["traffic_congestion"]["status"] == "ok"
    assert len(fcast["traffic_congestion"]["points"]) == 12


def test_mis_report_exports():
    db = SessionLocal()
    for fmt in ("csv", "xlsx", "pdf"):
        content, fname, media = export_report(db, "traffic_congestion", fmt=fmt, days=7)
        assert len(content) > 200
        assert fname.endswith(f".{fmt}")
    db.close()


def test_api_endpoints():
    client = TestClient(app)
    assert client.get("/api/v1/health").status_code == 200

    ov = client.get("/api/v1/dashboard/overview")
    assert ov.status_code == 200
    assert ov.json()["kpis"]["sources_total"] >= 5

    assert client.get("/api/v1/locations").status_code == 200
    assert client.get("/api/v1/traffic").status_code == 200
    assert client.get("/api/v1/environment").status_code == 200
    assert client.get("/api/v1/mobility").status_code == 200
    assert client.get("/api/v1/alerts").status_code == 200
    assert client.get("/api/v1/sources").status_code == 200
    assert client.get("/api/v1/analytics/historical").status_code == 200

    csv_resp = client.get("/api/v1/reports/export/air_quality?format=csv&days=7")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
