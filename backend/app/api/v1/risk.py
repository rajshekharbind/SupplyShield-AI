"""Spoilage-risk scoring and prediction history API endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.tenancy import User
from app.schemas.risk import (
    RiskModelInfoResponse,
    SpoilagePredictionResponse,
    SpoilagePreviewRequest,
    SpoilageScoreResult,
)
from app.security.dependencies import get_current_user
from app.services.risk_service import (
    get_risk_model_info,
    list_shipment_risk_history,
    score_and_persist_shipment_risk,
    score_preview,
)

router = APIRouter(tags=["risk"])


@router.get(
    "/risk/model-info",
    response_model=RiskModelInfoResponse,
    summary="Expose active spoilage-risk ML model metadata and safety disclaimer",
)
def get_model_info(
    _current_user: User = Depends(get_current_user),
) -> RiskModelInfoResponse:
    return get_risk_model_info()


@router.post(
    "/risk/preview",
    response_model=SpoilageScoreResult,
    summary="Stateless what-if spoilage risk estimate (not a food-safety guarantee)",
)
def preview_risk(
    payload: SpoilagePreviewRequest,
    _current_user: User = Depends(get_current_user),
) -> SpoilageScoreResult:
    return score_preview(payload)


@router.post(
    "/shipments/{shipment_id}/risk/score",
    response_model=SpoilagePredictionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Score and persist relative spoilage risk for a shipment",
)
def score_shipment_risk(
    shipment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SpoilagePredictionResponse:
    prediction = score_and_persist_shipment_risk(db, actor=current_user, shipment_id=shipment_id)
    return SpoilagePredictionResponse.model_validate(prediction)


@router.get(
    "/shipments/{shipment_id}/risk/history",
    response_model=list[SpoilagePredictionResponse],
    summary="List historical spoilage-risk predictions for a shipment",
)
def get_shipment_risk_history(
    shipment_id: str,
    limit: int = Query(default=20, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SpoilagePredictionResponse]:
    rows = list_shipment_risk_history(db, actor=current_user, shipment_id=shipment_id, limit=limit)
    return [SpoilagePredictionResponse.model_validate(r) for r in rows]
