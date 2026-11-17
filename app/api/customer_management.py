import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.dependencies import require_admin_role
from app.db.database import (
    create_audit_log,
    get_customer_details,
    list_customers,
    update_customer_status,
)
from app.schemas.customer_management import (
    CustomerListResponse,
    CustomerResponse,
    CustomerStatusUpdateRequest,
    CustomerStatusUpdateResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/customers",
    tags=["Customer Management"],
)


# ============================================================
# HELPERS
# ============================================================


def _get_ip_address(request: Request) -> str | None:
    """Get the direct client's IP address."""

    if request.client is None:
        return None

    return request.client.host


def _public_customer(customer: dict) -> dict:
    """Return only safe public customer fields."""

    allowed_fields = {
        "customer_id",
        "full_name",
        "email",
        "is_active",
        "created_at",
        "updated_at",
    }

    return {key: customer[key] for key in allowed_fields if key in customer}


def _record_audit_log(
    admin_id: str,
    action: str,
    customer_id: str,
    request: Request,
    details: dict | None = None,
) -> None:
    """
    Attempt audit logging without changing
    the result of the primary customer operation.
    """

    try:
        create_audit_log(
            admin_id=admin_id,
            action=action,
            entity_type="customer",
            entity_id=customer_id,
            details=details,
            ip_address=_get_ip_address(request),
        )

    except Exception:
        logger.exception(
            "Customer audit logging failed: action=%s actor_admin_id=%s customer_id=%s",
            action,
            admin_id,
            customer_id,
        )


def _raise_database_error(exc: ValueError) -> None:
    """Convert database validation errors to HTTP errors."""

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(exc),
    ) from exc


# ============================================================
# LIST CUSTOMERS
# ADMIN + SUPER_ADMIN
# ============================================================


@router.get(
    "",
    response_model=CustomerListResponse,
)
def get_customer_list(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    current_admin: dict = Depends(require_admin_role("admin", "super_admin")),
):
    """Get paginated customer accounts."""

    try:
        result = list_customers(
            limit=limit,
            offset=offset,
            is_active=is_active,
            search=search,
        )

    except ValueError as exc:
        _raise_database_error(exc)

    result["items"] = [_public_customer(customer) for customer in result["items"]]

    return result


# ============================================================
# GET CUSTOMER DETAILS
# ADMIN + SUPER_ADMIN
# ============================================================


@router.get(
    "/{customer_id}",
    response_model=CustomerResponse,
)
def get_customer_detail(
    customer_id: str,
    current_admin: dict = Depends(require_admin_role("admin", "super_admin")),
):
    """Get safe details of a specific customer."""

    try:
        customer = get_customer_details(customer_id)

    except ValueError as exc:
        _raise_database_error(exc)

    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )

    return _public_customer(customer)


# ============================================================
# UPDATE CUSTOMER STATUS
# SUPER_ADMIN ONLY
# ============================================================


@router.patch(
    "/{customer_id}/status",
    response_model=CustomerStatusUpdateResponse,
)
def update_customer_status_endpoint(
    customer_id: str,
    payload: CustomerStatusUpdateRequest,
    request: Request,
    current_admin: dict = Depends(require_admin_role("super_admin")),
):
    """Activate or deactivate a customer account."""

    # Retrieve existing customer to verify existence
    # and capture the previous status for audit logging.
    try:
        existing_customer = get_customer_details(customer_id)

    except ValueError as exc:
        _raise_database_error(exc)

    if existing_customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )

    previous_status = existing_customer["is_active"]

    try:
        updated_customer = update_customer_status(
            customer_id=customer_id,
            is_active=payload.is_active,
        )

    except ValueError as exc:
        _raise_database_error(exc)

    if updated_customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found.",
        )

    _record_audit_log(
        admin_id=current_admin["admin_id"],
        action="customer_status_updated",
        customer_id=customer_id,
        request=request,
        details={
            "previous_is_active": previous_status,
            "new_is_active": payload.is_active,
        },
    )

    message = (
        "Customer account activated successfully."
        if payload.is_active
        else "Customer account deactivated successfully."
    )

    return {
        "message": message,
        "customer": _public_customer(updated_customer),
    }
