"""Shipment management and telemetry ingestion endpoints (RBAC + org-isolated)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.enums import ShipmentStatus, UserRole
from app.db.session import get_db
from app.models.tenancy import User
from app.schemas.shipments import (
    GpsEventResponse,
    SensorReadingResponse,
    ShipmentCreateRequest,
    ShipmentDetailResponse,
    ShipmentResponse,
    ShipmentStatusUpdateRequest,
    TelemetryHistoryResponse,
    TelemetryIngestRequest,
    TelemetryIngestResponse,
)
from app.security.dependencies import get_current_user, require_roles
from app.services.realtime_hub import telemetry_hub
from app.services.shipment_service import (
    create_shipment,
    get_shipment_detail,
    get_telemetry_history,
    ingest_shipment_telemetry,
    list_org_shipments,
    update_shipment_status,
)

router = APIRouter(prefix="/shipments", tags=["shipments"])


@router.get("", response_model=list[ShipmentResponse], summary="List caller organization shipments")
def list_shipments(
    status_filter: ShipmentStatus | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ShipmentResponse]:
    rows = list_org_shipments(
        db,
        organization_id=current_user.organization_id,
        status_filter=status_filter,
    )
    return [ShipmentResponse.model_validate(s) for s in rows]


@router.post(
    "",
    response_model=ShipmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a perishable shipment (ops_admin or farmer)",
)
def create_shipment_endpoint(
    payload: ShipmentCreateRequest,
    current_user: User = Depends(require_roles(UserRole.OPS_ADMIN, UserRole.FARMER)),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    shipment = create_shipment(db, actor=current_user, payload=payload)
    return ShipmentResponse.model_validate(shipment)


@router.get(
    "/{shipment_id}",
    response_model=ShipmentDetailResponse,
    summary="Get shipment detail including latest GPS and sensor readings",
)
def get_shipment_endpoint(
    shipment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShipmentDetailResponse:
    return get_shipment_detail(db, actor=current_user, shipment_id=shipment_id)


@router.patch(
    "/{shipment_id}/status",
    response_model=ShipmentResponse,
    summary="Transition shipment status following the lifecycle FSM",
)
def update_status_endpoint(
    shipment_id: str,
    payload: ShipmentStatusUpdateRequest,
    current_user: User = Depends(
        require_roles(UserRole.OPS_ADMIN, UserRole.FARMER, UserRole.TRANSPORTER)
    ),
    db: Session = Depends(get_db),
) -> ShipmentResponse:
    shipment = update_shipment_status(
        db,
        actor=current_user,
        shipment_id=shipment_id,
        target_status=payload.status,
        reason=payload.reason,
    )
    return ShipmentResponse.model_validate(shipment)


@router.post(
    "/{shipment_id}/telemetry",
    response_model=TelemetryIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest GPS + cold-chain telemetry and detect anomalies",
)
def ingest_telemetry_endpoint(
    shipment_id: str,
    payload: TelemetryIngestRequest,
    current_user: User = Depends(require_roles(UserRole.OPS_ADMIN, UserRole.TRANSPORTER)),
    db: Session = Depends(get_db),
) -> TelemetryIngestResponse:
    # Kept sync so SQLAlchemy I/O executes in FastAPI's threadpool without blocking the loop.
    result = ingest_shipment_telemetry(
        db,
        actor=current_user,
        shipment_id=shipment_id,
        payload=payload,
    )
    telemetry_hub.broadcast_threadsafe(
        current_user.organization_id,
        {
            "event": "shipment.telemetry",
            "data": result.model_dump(mode="json"),
        },
    )
    return result


@router.get(
    "/{shipment_id}/telemetry",
    response_model=TelemetryHistoryResponse,
    summary="Fetch recent GPS and sensor telemetry history",
)
def telemetry_history_endpoint(
    shipment_id: str,
    limit: int = Query(default=50, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TelemetryHistoryResponse:
    gps_rows, sensor_rows = get_telemetry_history(
        db,
        actor=current_user,
        shipment_id=shipment_id,
        limit=limit,
    )
    return TelemetryHistoryResponse(
        shipment_id=shipment_id,
        gps_events=[GpsEventResponse.model_validate(g) for g in gps_rows],
        sensor_readings=[SensorReadingResponse.model_validate(s) for s in sensor_rows],
    )
