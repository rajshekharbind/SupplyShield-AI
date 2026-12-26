"""Service translating shipment telemetry into ML spoilage-risk predictions."""

from datetime import timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.enums import DataSource, RiskLevel
from app.db.mixins import utc_now
from app.models.catalog import Product
from app.models.telemetry import SensorReading, SpoilagePrediction
from app.models.tenancy import User
from app.schemas.risk import (
    RiskModelInfoResponse,
    SpoilagePreviewRequest,
    SpoilageScoreResult,
)
from app.services.anomaly_detector import compute_delay_minutes
from app.services.audit_service import record_audit_event
from app.services.shipment_service import _load_shipment_or_raise
from ml.predictor import get_active_model_info, predict_spoilage_risk
from ml.schema import GRADE_SCORES, resolve_product_profile


def get_risk_model_info() -> RiskModelInfoResponse:
    """Return active ML model metadata (or heuristic fallback) with safety disclaimer."""
    info = get_active_model_info()
    return RiskModelInfoResponse(
        model_version=info["model_version"],
        dataset_type=info["dataset_type"],
        is_fallback=info["is_fallback"],
        is_safety_guarantee=False,
        feature_names=info["feature_names"],
        disclaimer=info["disclaimer"],
    )


def build_features_from_preview(payload: SpoilagePreviewRequest) -> dict[str, float]:
    """Convert a stateless what-if request into the canonical ML feature vector."""
    profile = resolve_product_profile(payload.product_name)
    temp_max = payload.temp_max_c if payload.temp_max_c is not None else payload.temp_mean_c
    excess_c = max(0.0, payload.temp_mean_c - profile.temp_max_c)
    deg_hrs = excess_c * (payload.travel_hours + payload.delay_hours * 0.7)
    hum_dev = max(
        0.0,
        profile.humidity_min_pct - payload.humidity_mean_pct,
        payload.humidity_mean_pct - profile.humidity_max_pct,
    )
    return {
        "product_code": float(profile.code),
        "temp_mean_c": payload.temp_mean_c,
        "temp_max_c": max(payload.temp_mean_c, temp_max),
        "temp_excess_deg_hrs": round(deg_hrs, 2),
        "humidity_mean_pct": payload.humidity_mean_pct,
        "humidity_deviation_pct": round(hum_dev, 2),
        "travel_hours": payload.travel_hours,
        "delay_hours": payload.delay_hours,
        "harvest_age_hours": payload.harvest_age_hours,
        "reefer_fault": 1.0 if payload.reefer_fault else 0.0,
        "initial_grade_score": GRADE_SCORES.get(payload.initial_grade.upper(), 0.78),
    }


def score_preview(payload: SpoilagePreviewRequest) -> SpoilageScoreResult:
    """Stateless spoilage-risk scoring for what-if dashboards and tests."""
    features = build_features_from_preview(payload)
    out = predict_spoilage_risk(features)
    return SpoilageScoreResult(
        risk_score=out["risk_score"],
        risk_level=RiskLevel(out["risk_level"]),
        estimated_window_hours=out["estimated_window_hours"],
        model_version=out["model_version"],
        feature_contributions=out["feature_contributions"],
        is_safety_guarantee=False,
        disclaimer=out["disclaimer"],
    )


def score_and_persist_shipment_risk(
    db: Session,
    *,
    actor: User,
    shipment_id: str,
) -> SpoilagePrediction:
    """Compute relative spoilage risk from shipment history and persist record."""
    shipment = _load_shipment_or_raise(db, actor=actor, shipment_id=shipment_id)
    now = utc_now()

    primary_product_name = "Tomato"
    harvest_age_h = 12.0
    grade_letter = "A"
    if shipment.items:
        item = shipment.items[0]
        grade_letter = item.initial_grade
        prod = db.scalar(select(Product).where(Product.id == item.product_id))
        if prod is not None:
            primary_product_name = prod.name
        if item.harvested_at is not None:
            h_ts = (
                item.harvested_at
                if item.harvested_at.tzinfo
                else item.harvested_at.replace(tzinfo=timezone.utc)
            )
            harvest_age_h = max(0.0, (now - h_ts).total_seconds() / 3600.0)

    readings = list(
        db.scalars(
            select(SensorReading)
            .where(SensorReading.shipment_id == shipment.id)
            .order_by(SensorReading.recorded_at.desc())
            .limit(48)
        ).all()
    )

    profile = resolve_product_profile(primary_product_name)
    if readings:
        temp_mean = sum(r.temperature_c for r in readings) / len(readings)
        temp_max = max(r.temperature_c for r in readings)
        hum_vals = [r.humidity_pct for r in readings if r.humidity_pct is not None]
        hum_mean = sum(hum_vals) / len(hum_vals) if hum_vals else 85.0
        any_fault = any(r.reefer_fault for r in readings)
    else:
        temp_mean = (profile.temp_min_c + profile.temp_max_c) / 2.0
        temp_max = temp_mean
        hum_mean = (profile.humidity_min_pct + profile.humidity_max_pct) / 2.0
        any_fault = False

    if shipment.dispatched_at is not None:
        d_ts = (
            shipment.dispatched_at
            if shipment.dispatched_at.tzinfo
            else shipment.dispatched_at.replace(tzinfo=timezone.utc)
        )
        travel_h = max(0.0, (now - d_ts).total_seconds() / 3600.0)
    else:
        travel_h = 0.0

    delay_h = compute_delay_minutes(shipment.eta_original, shipment.eta_current) / 60.0

    preview = SpoilagePreviewRequest(
        product_name=primary_product_name,
        temp_mean_c=round(temp_mean, 2),
        temp_max_c=round(temp_max, 2),
        humidity_mean_pct=round(hum_mean, 2),
        travel_hours=round(travel_h, 2),
        delay_hours=round(delay_h, 2),
        harvest_age_hours=round(harvest_age_h, 2),
        reefer_fault=any_fault,
        initial_grade=grade_letter,
    )
    out = score_preview(preview)

    prediction = SpoilagePrediction(
        shipment_id=shipment.id,
        risk_score=out.risk_score,
        risk_level=out.risk_level,
        estimated_window_hours=out.estimated_window_hours,
        model_version=out.model_version,
        feature_contributions=out.feature_contributions,
        is_safety_guarantee=False,
        data_source=DataSource.SYNTHETIC_DEMO
        if shipment.data_source == DataSource.SYNTHETIC_DEMO
        else shipment.data_source,
    )
    db.add(prediction)
    db.flush()

    record_audit_event(
        db,
        organization_id=actor.organization_id,
        actor_user_id=actor.id,
        action="risk.scored",
        entity_type="spoilage_prediction",
        entity_id=prediction.id,
        payload={
            "shipment_id": shipment.id,
            "risk_score": prediction.risk_score,
            "model_version": prediction.model_version,
        },
    )
    db.commit()
    db.refresh(prediction)
    return prediction


def list_shipment_risk_history(
    db: Session,
    *,
    actor: User,
    shipment_id: str,
    limit: int = 20,
) -> list[SpoilagePrediction]:
    shipment = _load_shipment_or_raise(db, actor=actor, shipment_id=shipment_id)
    stmt = (
        select(SpoilagePrediction)
        .where(SpoilagePrediction.shipment_id == shipment.id)
        .order_by(SpoilagePrediction.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())
