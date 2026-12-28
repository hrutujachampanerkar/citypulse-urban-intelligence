from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class AlertStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(acknowledged|resolved|active)$")
    resolution_note: Optional[str] = Field(None, max_length=500)


class ReportGenerateRequest(BaseModel):
    report_type: str
    format: str = Field("csv", pattern="^(csv|xlsx|pdf|json)$")
    days: int = Field(7, ge=1, le=90)


class WeatherReadingOut(BaseModel):
    id: int
    location_id: int
    location_name: str
    zone: str
    latitude: float
    longitude: float
    temperature_c: Optional[float]
    feels_like_c: Optional[float]
    humidity_pct: Optional[float]
    rainfall_mm: Optional[float]
    wind_speed_kmh: Optional[float]
    pressure_hpa: Optional[float]
    condition: Optional[str]
    data_classification: str
    source_name: str
    observed_at_utc: str
    observed_at_ist: str


class IngestionTriggerRequest(BaseModel):
    source_key: Optional[str] = None
    include_bootstrap: bool = False


class GenericMessage(BaseModel):
    status: str
    message: str
    details: Optional[dict[str, Any]] = None
