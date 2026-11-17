import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from app.api.dependencies import require_admin_role
from app.db.database import (
    create_audit_log,
    get_admin_order_details,
    list_admin_orders,
)
from app.schemas.order_management import (
    AdminOrderDetailResponse,
    AdminOrderListResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/orders",
    tags=["Admin Order Management"],
)

# Only admin and super_admin can access these endpoints.
admin_order_access = require_admin_role("admin", "super_admin")


def _record_order_audit(
    admin_id: str,
    action: str,
    request: Request,
    entity_id: str | None = None,
    details: dict | None = None,
) -> None:
    """Record order access without affecting the primary API response."""

    try:
        create_audit_log(
            admin_id=admin_id,
            action=action,
            entity_type="order",
            entity_id=entity_id,
            details=details,
            ip_address=(request.client.host if request.client is not None else None),
        )
    except Exception:
        logger.exception(
            "Failed to record order access audit. Admin ID: %s, Action: %s",
            admin_id,
            action,
        )


# ============================================================
# ADMIN ORDER LIST
# ============================================================


@router.get(
    "",
    response_model=AdminOrderListResponse,
)
def get_orders_for_admin(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    order_status: str | None = Query(
        default=None,
        alias="status",
        max_length=30,
    ),
    search: str | None = Query(
        default=None,
        max_length=200,
    ),
    current_admin: dict = Depends(admin_order_access),
):
    """List orders for authorized admin users."""

    try:
        result = list_admin_orders(
            limit=limit,
            offset=offset,
            status=order_status,
            search=search,
        )

        _record_order_audit(
            admin_id=current_admin["admin_id"],
            action="admin_order_list_viewed",
            request=request,
            details={
                "limit": limit,
                "offset": offset,
            },
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except sqlite3.Error:
        logger.exception(
            "Database error while listing admin orders. Admin ID: %s",
            current_admin.get("admin_id"),
        )
        raise HTTPException(
            status_code=503,
            detail="Order information is temporarily unavailable.",
        )


# ============================================================
# ADMIN ORDER DETAILS
# ============================================================


@router.get(
    "/{order_id}",
    response_model=AdminOrderDetailResponse,
)
def get_order_details_for_admin(
    request: Request,
    order_id: str = Path(
        min_length=1,
        max_length=100,
    ),
    current_admin: dict = Depends(admin_order_access),
):
    """Get detailed order information for authorized admins."""

    try:
        order = get_admin_order_details(order_id)

        if order is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        _record_order_audit(
            admin_id=current_admin["admin_id"],
            action="admin_order_details_viewed",
            request=request,
            entity_id=order_id,
            details={
                "order_id": order_id,
            },
        )

        return order

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except sqlite3.Error:
        logger.exception(
            "Database error while retrieving admin order details. "
            "Admin ID: %s, Order ID: %s",
            current_admin.get("admin_id"),
            order_id,
        )
        raise HTTPException(
            status_code=503,
            detail="Order information is temporarily unavailable.",
        )
