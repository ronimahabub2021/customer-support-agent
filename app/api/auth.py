import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.dependencies import get_current_customer
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.db.database import (
    create_customer,
    get_customer_by_email,
)
from app.schemas.auth import (
    CustomerProfileResponse,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


# ============================================================
# CUSTOMER REGISTRATION
# ============================================================


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
def register_customer_api(request: Request, payload: RegisterRequest):

    normalized_email = str(payload.email).strip().lower()

    try:
        existing_customer = get_customer_by_email(normalized_email)

        if existing_customer:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        password_hash = hash_password(payload.password)

        customer_id = create_customer(
            full_name=payload.full_name,
            email=normalized_email,
            password_hash=password_hash,
        )

        return RegisterResponse(
            message="Customer account created successfully.",
            customer_id=customer_id,
            full_name=payload.full_name,
            email=normalized_email,
        )

    except HTTPException:
        raise

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    except Exception:
        logger.exception("Customer registration failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create customer account.",
        )


# ============================================================
# CUSTOMER LOGIN
# ============================================================


@router.post(
    "/login",
    response_model=LoginResponse,
)
@limiter.limit("10/minute")
def login_customer_api(request: Request, payload: LoginRequest):

    normalized_email = str(payload.email).strip().lower()

    try:
        customer = get_customer_by_email(normalized_email)

    except sqlite3.Error:
        logger.exception("Database error during customer login")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        )

    # Avoid revealing whether an email exists.
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Verify password
    if not verify_password(
        payload.password,
        customer["password_hash"],
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Reject inactive accounts
    if not customer["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer account is inactive.",
        )

    # Generate JWT
    access_token = create_access_token(
        data={
            "sub": customer["customer_id"],
        }
    )

    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# ============================================================
# CURRENT CUSTOMER PROFILE
# ============================================================


@router.get(
    "/me",
    response_model=CustomerProfileResponse,
)
def get_my_profile(
    customer: dict = Depends(get_current_customer),
):

    return CustomerProfileResponse(
        customer_id=customer["customer_id"],
        full_name=customer["full_name"],
        email=customer["email"],
        is_active=bool(customer["is_active"]),
        created_at=customer["created_at"],
    )
