import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.dependencies import get_current_admin
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import (
    create_admin_access_token,
    verify_password,
)
from app.db.database import (
    create_audit_log,
    get_admin_by_email,
)
from app.schemas.admin_auth import (
    AdminLoginRequest,
    AdminLoginResponse,
    AdminProfileResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/auth",
    tags=["Admin Authentication"],
)


def _record_admin_login(
    admin_id: str,
    action: str,
    request: Request,
) -> None:
    """Record an admin login event without storing sensitive credentials."""

    ip_address = request.client.host if request.client is not None else None

    try:
        create_audit_log(
            admin_id=admin_id,
            action=action,
            entity_type="admin",
            entity_id=admin_id,
            details={},
            ip_address=ip_address,
        )

    except Exception:
        logger.exception("Failed to record admin login audit event")


@router.post(
    "/login",
    response_model=AdminLoginResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
def admin_login(
    payload: AdminLoginRequest,
    request: Request,
):

    normalized_email = str(payload.email).strip().lower()

    try:
        admin = get_admin_by_email(normalized_email)

    except sqlite3.Error:
        logger.exception("Database error during admin login")

        raise HTTPException(
            status_code=503,
            detail="Authentication service temporarily unavailable.",
        )

    if admin is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    password_valid = verify_password(
        payload.password,
        admin["password_hash"],
    )

    if not password_valid:
        _record_admin_login(
            admin_id=admin["admin_id"],
            action="admin_login_failed",
            request=request,
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not admin["is_active"]:
        _record_admin_login(
            admin_id=admin["admin_id"],
            action="admin_login_blocked",
            request=request,
        )

        raise HTTPException(
            status_code=403,
            detail="Admin account is inactive.",
        )

    access_token = create_admin_access_token(admin["admin_id"])

    _record_admin_login(
        admin_id=admin["admin_id"],
        action="admin_login_success",
        request=request,
    )

    return AdminLoginResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        admin_id=admin["admin_id"],
        full_name=admin["full_name"],
        email=admin["email"],
        role=admin["role"],
    )


@router.get(
    "/me",
    response_model=AdminProfileResponse,
)
def get_admin_profile(
    current_admin: dict = Depends(get_current_admin),
):

    return AdminProfileResponse(
        admin_id=current_admin["admin_id"],
        full_name=current_admin["full_name"],
        email=current_admin["email"],
        role=current_admin["role"],
        is_active=bool(current_admin["is_active"]),
        created_at=current_admin["created_at"],
    )
