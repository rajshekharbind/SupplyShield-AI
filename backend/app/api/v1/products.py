"""Product catalog endpoints (read for authenticated users, write for ops_admin)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.db.enums import UserRole
from app.db.session import get_db
from app.models.catalog import Product
from app.models.tenancy import User
from app.schemas.products import ProductCreateRequest, ProductResponse
from app.security.dependencies import get_current_user, require_roles
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[ProductResponse], summary="List perishable products")
def list_products(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProductResponse]:
    rows = db.scalars(select(Product).order_by(Product.name.asc())).all()
    return [ProductResponse.model_validate(p) for p in rows]


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a product specification to the catalog",
)
def create_product(
    payload: ProductCreateRequest,
    current_user: User = Depends(require_roles(UserRole.OPS_ADMIN)),
    db: Session = Depends(get_db),
) -> ProductResponse:
    if db.scalar(select(Product).where(Product.name == payload.name.strip())):
        raise ConflictError(
            "Product with this name already exists.",
            details={"name": payload.name},
        )
    product = Product(**payload.model_dump())
    product.name = payload.name.strip()
    db.add(product)
    db.flush()
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="product.created",
        entity_type="product",
        entity_id=product.id,
    )
    db.commit()
    db.refresh(product)
    return ProductResponse.model_validate(product)
