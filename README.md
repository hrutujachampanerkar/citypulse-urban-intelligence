# CityPulse – Real-Time Urban Intelligence & Smart City Analytics Platform

**Initial Demonstration City:** Mumbai, Maharashtra, India  
**Timezone Storage / Display:** UTC stored in DB · `Asia/Kolkata` (IST) displayed in UI  

CityPulse is a full-stack smart city analytics platform designed for Data Analytics, Business Intelligence, and Data Engineering portfolios. It continuously collects urban telemetry, validates and deduplicates observations, stores time-series and geospatial coordinates, runs Scikit-learn analytics and forecasting, triggers automated urban alerts, pushes real-time updates over WebSockets, and generates downloadable MIS reports in CSV, Excel, and PDF.

---

## Architecture

```text
External APIs / Official Feeds
        ↓
Async Python Collectors (httpx + retry + exponential backoff)
        ↓
Validation, Cleaning & Duplicate Prevention
        ↓
SQLAlchemy ORM (SQLite local default / PostgreSQL + PostGIS via Docker)
        ↓
AI Analytics & Forecasting (Pandas, NumPy, Scikit-learn)
        ↓
FastAPI REST API + WebSocket Stream (/ws/citypulse)
        ↓
React + TypeScript + Tailwind + Recharts + Leaflet Dashboard
```

---

## Data Source Honesty & Classification

Every observation and UI card explicitly displays its classification badge:

| Badge | Meaning |
|---|---|
| `LIVE API` | Genuine external live API (Open-Meteo Weather & Air Quality APIs) |
| `OFFICIAL STATIC` | Verified static public transport routes (BEST, Mumbai Metro, Suburban Rail) |
| `SIMULATED` | Labelled fallback model when paid keys (`TOMTOM_API_KEY`, GTFS-RT) are absent |
| `DERIVED ML` | Automated alerts, correlations, KMeans clusters, anomalies, and Ridge forecasts |

### Verified External Sources

| Source | Category | Auth Required | Refresh | Notes |
|---|---|---|---|---|
| **Open-Meteo Weather API** | Weather | No | 15 min | Live temp, humidity, rainfall, wind, pressure across 8 Mumbai zones |
| **Open-Meteo Air Quality API** | Air Quality | No | 30 min | Direct US EPA AQI + PM2.5, PM10, NO₂, O₃, SO₂, CO. CPCB sub-index derived |
| **OpenAQ v3** | Air Quality | `OPENAQ_API_KEY` | 60 min | Optional ground-station supplement; reports `awaiting_key` when absent |
| **TomTom Traffic Flow API** | Traffic | `TOMTOM_API_KEY` | 5 min | Optional live road flow; transparently falls back to `SIMULATED` |
| **Mumbai Transit (BEST/Metro/Rail)** | Mobility | No (Static) | 10 min | Verified static routes; operational delay telemetry marked `SIMULATED` |

---

## Quick Start (Local, Zero External DB Required)

### 1. Backend (FastAPI + APScheduler + ML + MIS)

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- Swagger API Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/v1/health`
- WebSocket Stream: `ws://localhost:8000/ws/citypulse`

### 2. Frontend (React + TypeScript + Vite + Tailwind)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 3. Docker Compose (PostgreSQL + PostGIS + Backend + Frontend)

```bash
cp .env.example .env
docker compose up --build
```

---

## Core Modules (10 Pages)

1. **Command Center** – Live KPIs, 24h congestion & AQI charts, Mumbai map overview, recent alerts.
2. **Traffic Intelligence** – Interactive corridor map, filters (zone/condition/window), legend, speed trends.
3. **Environmental Intelligence** – PM2.5/PM10/NO₂/O₃ comparisons, direct US EPA vs derived CPCB AQI.
4. **Urban Mobility** – BEST buses, Mumbai Metro lines, Suburban Rail routes with static vs simulated badges.
5. **Alert Management** – Automated threshold engine with Acknowledge / Resolve lifecycle persisted in DB.
6. **AI Analytics** – Weather↔Pollution Pearson correlation, KMeans corridor clustering, IsolationForest anomaly detection, 24h Ridge forecasting with MAE/RMSE/R² and explicit limitations.
7. **City Map** – Leaflet interactive geospatial layer switcher (Stations, Traffic, Incidents) with verified Mumbai coordinates.
8. **Historical Trends** – Diurnal IST time-of-day profiles and zone-wise comparisons.
9. **MIS Reporting** – 7 live database reports with preview and CSV, styled Excel (`.xlsx`), and PDF (`.pdf`) exports.
10. **Data Sources** – Source registry, API health, ingestion logs, and manual collector trigger.

---

## Running Tests

```bash
cd backend
pytest -v
```

---

## Development Checklist

- [x] Architecture, Mumbai verified coordinates & data source registry
- [x] Async live API collectors (Open-Meteo Weather & AQ) + configurable OpenAQ/TomTom
- [x] Data validation, duplicate prevention & UTC/IST handling
- [x] 14-table SQLAlchemy database schema (SQLite local + PostgreSQL/PostGIS Docker)
- [x] FastAPI REST endpoints & auto-reconnecting WebSocket broadcast
- [x] 10-module React + TypeScript UI with Dark/Light mode & CityPulse palette
- [x] Interactive Leaflet Mumbai geospatial map
- [x] Scikit-learn analytics (correlation, KMeans, IsolationForest, Ridge forecast)
- [x] Automated alert engine & MIS reporting (CSV / Excel / PDF)
- [x] Pytest suite & production Docker Compose configuration
