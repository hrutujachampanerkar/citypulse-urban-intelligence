from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    APP_NAME: str = "CityPulse Urban Intelligence"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    CITY_NAME: str = "Mumbai"
    CITY_REGION: str = "Maharashtra, India"
    TIMEZONE_DISPLAY: str = "Asia/Kolkata"
    SECRET_KEY: str = "citypulse-dev-secret-change-in-production"
    ADMIN_API_KEY: str = "citypulse-admin-local"

    # Database (defaults to SQLite for zero-config local run; use Postgres+PostGIS+Timescale in Docker)
    DATABASE_URL: str = "sqlite:///./citypulse.db"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # External APIs (free no-key APIs enabled by default; paid/keyed APIs optional)
    OPEN_METEO_WEATHER_URL: str = "https://api.open-meteo.com/v1/forecast"
    OPEN_METEO_AQ_URL: str = "https://air-quality-api.open-meteo.com/v1/air-quality"
    OPENAQ_API_URL: str = "https://api.openaq.org/v3"
    OPENAQ_API_KEY: str = ""
    OPENWEATHER_API_KEY: str = ""
    TOMTOM_API_KEY: str = ""
    HERE_API_KEY: str = ""

    # Ingestion settings
    ENABLE_SCHEDULER: bool = True
    ENABLE_SIMULATION_FALLBACK: bool = True
    WEATHER_INTERVAL_MINUTES: int = 15
    AIR_QUALITY_INTERVAL_MINUTES: int = 30
    TRAFFIC_INTERVAL_MINUTES: int = 5
    TRANSPORT_INTERVAL_MINUTES: int = 10
    REQUEST_TIMEOUT_SECONDS: int = 15
    MAX_RETRIES: int = 3

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
