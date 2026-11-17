import logging
import sqlite3

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)

from app.api.dependencies import require_admin_role
from app.core.security import hash_password
from app.db.database import (
    create_admin,
    create_audit_log,
    deactivate_admin,
    get_admin_by_id,
    get_audit_logs,
    list_admins,
    update_admin,
)
from app.schemas.admin_management import (
    AdminCreateRequest,
    AdminListResponse,
    AdminResponse,
    AdminUpdateRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/management",
    tags=["Admin Management"],
)


# ============================================================
# HELPERS
# ============================================================


def _get_ip_address(request: Request) -> str | None:
    """Get the direct client's IP address."""

    if request.client is None:
        return None

    return request.client.host


def _public_admin(admin: dict) -> dict:
    """Return only safe public admin fields."""

    allowed_fields = {
        "admin_id",
        "full_name",
        "email",
        "role",
        "is_active",
        "created_at",
        "updated_at",
    }

    return {key: admin[key] for key in allowed_fields if key in admin}


def _record_audit_log(
    admin_id: str,
    action: str,
    entity_id: str | None,
    request: Request,
    details: dict | None = None,
) -> None:
    """
    Attempt audit logging without changing
    the result of the primary admin operation.
    """

    try:
        create_audit_log(
            admin_id=admin_id,
            action=action,
            entity_type="admin",
            entity_id=entity_id,
            details=details,
            ip_address=_get_ip_address(request),
        )

    except Exception:
        logger.exception(
            "Audit logging failed: action=%s actor_admin_id=%s entity_id=%s",
            action,
            admin_id,
            entity_id,
        )


def _raise_database_error(exc: ValueError) -> None:
    """Convert database validation errors to HTTP errors."""

    message = str(exc)

    protected_messages = (
        "last active super admin",
        "last active super administrator",
    )

    if any(item in message.lower() for item in protected_messages):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        ) from exc

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=message,
    ) from exc


# ============================================================
# CREATE ADMIN
# SUPER_ADMIN ONLY
# ============================================================


@router.post(
    "",
    response_model=AdminResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_admin_endpoint(
    payload: AdminCreateRequest,
    request: Request,
    current_admin: dict = Depends(require_admin_role("super_admin")),
):
    """Create a new admin account."""

    try:
        admin_id = create_admin(
            full_name=payload.full_name.strip(),
            email=str(payload.email).strip().lower(),
            password_hash=hash_password(payload.password),
            role=payload.role,
        )

    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An admin with this email already exists.",
        ) from exc

    except ValueError as exc:
        _raise_database_error(exc)

    admin = get_admin_by_id(admin_id)

    if admin is None:
        logger.error(
            "Created admin could not be retrieved: %s",
            admin_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Admin was created but could not be retrieved.",
        )

    _record_audit_log(
        admin_id=current_admin["admin_id"],
        action="admin_created",
        entity_id=admin_id,
        request=request,
        details={
            "created_email": str(payload.email).strip().lower(),
            "created_role": payload.role,
        },
    )

    return _public_admin(admin)


# ============================================================
# LIST ADMINS
# ADMIN + SUPER_ADMIN
# ============================================================


@router.get(
    "",
    response_model=AdminListResponse,
)
def get_admin_list(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    role: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    current_admin: dict = Depends(require_admin_role("admin", "super_admin")),
):
    """Get paginated admin accounts."""

    try:
        result = list_admins(
            limit=limit,
            offset=offset,
            role=role,
            is_active=is_active,
            search=search,
        )

    except ValueError as exc:
        _raise_database_error(exc)

    result["items"] = [_public_admin(admin) for admin in result["items"]]

    return result


# ============================================================
# UPDATE ADMIN
# SUPER_ADMIN ONLY
# ============================================================


@router.patch(
    "/{admin_id}",
    response_model=AdminResponse,
)
def update_admin_endpoint(
    admin_id: str,
    payload: AdminUpdateRequest,
    request: Request,
    current_admin: dict = Depends(require_admin_role("super_admin")),
):
    """Update an existing admin account."""

    existing_admin = get_admin_by_id(admin_id)

    if existing_admin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Admin not found.",
        )

    update_data = {
        key: value
        for key, value in payload.model_dump(exclude_unset=True).items()
        if value is not None
    }

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one field must be provided.",
        )

    # Prevent self-deactivation through PATCH.
    if admin_id == current_admin["admin_id"] and update_data.get("is_active") is False:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot deactivate your own account.",
        )

    if "full_name" in update_data:
        if update_data["full_name"] is not None:
            update_data["full_name"] = update_data["full_name"].strip()

    if "email" in update_data:
        if update_data["email"] is not None:
            update_data["email"] = str(update_data["email"]).strip().lower()

    try:
        updated_admin = update_admin(
            admin_id=admin_id,
            **update_data,
        )

    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An admin with this email already exists.",
        ) from exc

    except ValueError as exc:
        _raise_database_error(exc)

    if updated_admin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Admin not found.",
        )

    _record_audit_log(
        admin_id=current_admin["admin_id"],
        action="admin_updated",
        entity_id=admin_id,
        request=request,
        details={
            "updated_fields": list(update_data.keys()),
        },
    )

    return _public_admin(updated_admin)


# ============================================================
# DEACTIVATE ADMIN
# SUPER_ADMIN ONLY
# ============================================================


@router.delete(
    "/{admin_id}",
    response_model=AdminResponse,
)
def deactivate_admin_endpoint(
    admin_id: str,
    request: Request,
    current_admin: dict = Depends(require_admin_role("super_admin")),
):
    """Soft-deactivate an admin account."""

    # Prevent self-deactivation.
    if admin_id == current_admin["admin_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot deactivate your own account.",
        )

    try:
        deactivated = deactivate_admin(admin_id)

    except ValueError as exc:
        _raise_database_error(exc)

    if deactivated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Admin not found.",
        )

    _record_audit_log(
        admin_id=current_admin["admin_id"],
        action="admin_deactivated",
        entity_id=admin_id,
        request=request,
    )

    return _public_admin(deactivated)


# ============================================================
# AUDIT LOGS
# ADMIN + SUPER_ADMIN
# ============================================================


@router.get(
    "/audit-logs",
)
def get_admin_audit_logs(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    admin_id: str | None = Query(default=None),
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    current_admin: dict = Depends(require_admin_role("admin", "super_admin")),
):
    """Retrieve paginated admin audit logs."""

    try:
        return get_audit_logs(
            limit=limit,
            offset=offset,
            admin_id=admin_id,
            action=action,
            entity_type=entity_type,
        )

    except ValueError as exc:
        _raise_database_error(exc)
