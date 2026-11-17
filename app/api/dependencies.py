import logging

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_access_token
from app.db.database import (
    create_audit_log,
    get_admin_by_id,
    get_customer_by_id,
)

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)


def _authenticate_customer(
    credentials: HTTPAuthorizationCredentials,
) -> dict:
    """Validate a JWT and return its active customer."""

    try:
        payload = decode_access_token(credentials.credentials)

    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # Reject tokens issued for non-customer purposes.
    # Normal customer JWTs do not contain a "purpose" claim.
    if payload.get("purpose") is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid customer authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    customer_id = payload.get("sub")

    if not customer_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    customer = get_customer_by_id(customer_id)

    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Customer account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not customer["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer account is inactive.",
        )

    customer.pop("password_hash", None)

    return customer


def get_current_customer(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """Require authentication for protected customer endpoints."""

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _authenticate_customer(credentials)


def get_optional_current_customer(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict | None:
    """Allow guests, but validate any supplied Authorization header."""

    authorization = request.headers.get("Authorization")

    if not authorization:
        return None

    # An Authorization header was supplied, but it was not a valid Bearer credential.
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication scheme.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _authenticate_customer(credentials)


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Admin authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)

    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired admin token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.get("purpose") != "admin":
        raise HTTPException(
            status_code=401,
            detail="Invalid admin authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    admin_id = payload.get("sub")

    if not admin_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid admin token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    admin = get_admin_by_id(admin_id)

    if admin is None:
        raise HTTPException(
            status_code=401,
            detail="Admin account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not admin["is_active"]:
        raise HTTPException(
            status_code=403,
            detail="Admin account is inactive.",
        )

    admin.pop("password_hash", None)

    return admin


# ============================================================
# ADMIN ROLE-BASED ACCESS CONTROL (RBAC)
# ============================================================

ALLOWED_ADMIN_ROLES = {
    "super_admin",
    "admin",
    "support",
}


def require_admin_role(*allowed_roles: str):
    """
    Require an authenticated admin with an authorized role.

    super_admin has access to every admin operation.
    Other roles must explicitly match allowed_roles.
    """

    if not allowed_roles:
        raise ValueError("At least one admin role must be specified.")

    invalid_roles = set(allowed_roles) - ALLOWED_ADMIN_ROLES

    if invalid_roles:
        raise ValueError(f"Invalid admin roles: {sorted(invalid_roles)}")

    def role_checker(
        request: Request,
        current_admin: dict = Depends(get_current_admin),
    ) -> dict:

        current_role = current_admin.get("role")

        if current_role == "super_admin":
            return current_admin

        if current_role not in allowed_roles:
            # Record denied access without exposing audit failures
            # to the API response.
            try:
                create_audit_log(
                    admin_id=current_admin["admin_id"],
                    action="admin_access_denied",
                    entity_type="system",
                    details={
                        "path": request.url.path,
                        "method": request.method,
                        "actor_role": current_role,
                        "required_roles": list(allowed_roles),
                    },
                    ip_address=(
                        request.client.host if request.client is not None else None
                    ),
                )
            except Exception:
                logger.exception(
                    "Failed to record admin access denial. Admin ID: %s, Path: %s",
                    current_admin.get("admin_id"),
                    request.url.path,
                )

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return current_admin

    return role_checker
