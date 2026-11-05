from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_access_token
from app.db.database import get_customer_by_id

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
