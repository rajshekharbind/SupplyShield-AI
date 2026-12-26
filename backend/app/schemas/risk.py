"""Pydantic schemas for spoilage-risk scoring and prediction history."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.enums import DataSource, RiskLevel


class SpoilagePreviewRequest(BaseModel):
    product_name: str = Field(default="Tomato", min_length=2, max_length=120)
    temp_mean_c: float = Field(ge=-40.0, le=60.0)
    temp_max_c: float | None = Field(default=None, ge=-40.0, le=70.0)
    humidity_mean_pct: float = Field(default=85.0, ge=0.0, le=100.0)
    travel_hours: float = Field(default=8.0, ge=0.0, le=500.0)
    delay_hours: float = Field(default=0.0, ge=0.0, le=500.0)
    harvest_age_hours: float = Field(default=12.0, ge=0.0, le=2000.0)
    reefer_fault: bool = False
    initial_grade: str = Field(default="A", min_length=1, max_length=40)


class SpoilageScoreResult(BaseModel):
    risk_score: float = Field(ge=0.0, le=100.0)
    risk_level: RiskLevel
    estimated_window_hours: float | None
    model_version: str
    feature_contributions: dict[str, float]
    is_safety_guarantee: bool = False
    disclaimer: str


class RiskModelInfoResponse(BaseModel):
    model_version: str
    dataset_type: str
    is_fallback: bool
    is_safety_guarantee: bool = False
    feature_names: list[str]
    disclaimer: str


class SpoilagePredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    shipment_id: str
    risk_score: float
    risk_level: RiskLevel
    estimated_window_hours: float | None
    model_version: str
    feature_contributions: dict[str, float]
    is_safety_guarantee: bool
    data_source: DataSource
    created_at: datetime
    disclaimer: str = (
        "Relative quality-degradation risk estimate only. "
        "Does NOT establish microbiological food safety."
    )
