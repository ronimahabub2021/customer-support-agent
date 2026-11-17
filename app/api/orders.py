import logging
import sqlite3
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

from app.api.dependencies import get_current_customer
from app.core.rate_limit import limiter
from app.core.security import create_access_token, decode_access_token
from app.db.database import (
    get_customer_orders,
    get_order_by_id,
    verify_order_ownership,
)
from app.schemas.orders import (
    OrderDetailResponse,
    OrderItemResponse,
    OrderListResponse,
    OrderSummary,
    OrderVerificationRequest,
    OrderVerificationResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/orders",
    tags=["Customer Orders"],
)

VERIFICATION_TOKEN_MINUTES = 5
VERIFICATION_TOKEN_SECONDS = VERIFICATION_TOKEN_MINUTES * 60


# ============================================================
# GET CUSTOMER ORDERS
# ============================================================

@router.get(
    "",
    response_model=OrderListResponse,
)
@limiter.limit("30/minute")
def list_customer_orders(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    current_customer: dict = Depends(get_current_customer),
):
    """
    Return only the authenticated customer's order summaries.
    Sensitive order information is intentionally excluded.
    """

    try:
        orders = get_customer_orders(
            customer_id=current_customer["customer_id"],
            limit=limit,
        )

        summaries = [
            OrderSummary(
                order_id=order["order_id"],
                status=order["status"],
                total_amount_paisa=order["total_amount_paisa"],
                currency=order["currency"],
                item_count=len(order.get("items", [])),
                created_at=order["created_at"],
                updated_at=order["updated_at"],
            )
            for order in orders
        ]

        return OrderListResponse(
            orders=summaries,
            total=len(summaries),
        )

    except sqlite3.Error:
        logger.exception("Database error while listing customer orders")

        raise HTTPException(
            status_code=503,
            detail="Order service is temporarily unavailable.",
        )


# ============================================================
# VERIFY ORDER OWNERSHIP
# ============================================================

@router.post(
    "/{order_id}/verify",
    response_model=OrderVerificationResponse,
)
@limiter.limit("10/minute")
def verify_customer_order(
    request: Request,
    order_id: str,
    verification_data: OrderVerificationRequest,
    current_customer: dict = Depends(get_current_customer),
):
    """
    Verify order ownership using the authenticated customer ID
    and the last four registered phone digits.

    Successful verification issues a short-lived,
    order-specific JWT.
    """

    customer_id = current_customer["customer_id"]

    try:
        is_verified = verify_order_ownership(
            order_id=order_id,
            customer_id=customer_id,
            customer_phone_last4=verification_data.phone_last4,
        )

        if not is_verified:
            raise HTTPException(
                status_code=404,
                detail="Order verification failed.",
            )

        verification_token = create_access_token(
            data={
                "sub": customer_id,
                "purpose": "order_verification",
                "order_id": order_id,
            },
            expires_delta=timedelta(
                minutes=VERIFICATION_TOKEN_MINUTES,
            ),
        )

        return OrderVerificationResponse(
            message="Order ownership verified successfully.",
            verification_token=verification_token,
            expires_in=VERIFICATION_TOKEN_SECONDS,
        )

    except HTTPException:
        raise

    except sqlite3.Error:
        logger.exception("Database error during order verification")

        raise HTTPException(
            status_code=503,
            detail="Order verification service is temporarily unavailable.",
        )


# ============================================================
# GET VERIFIED ORDER DETAILS
# ============================================================

@router.get(
    "/{order_id}",
    response_model=OrderDetailResponse,
)
@limiter.limit("30/minute")
def get_verified_order_details(
    request: Request,
    order_id: str,
    current_customer: dict = Depends(get_current_customer),
    verification_token: str | None = Header(
        default=None,
        alias="X-Order-Verification-Token",
    ),
):
    """
    Return sensitive order details only when:

    1. The normal customer JWT is valid.
    2. The verification token is valid and not expired.
    3. The token belongs to the authenticated customer.
    4. The token was issued for this exact order.
    5. The database confirms order ownership.
    """

    if not verification_token:
        raise HTTPException(
            status_code=401,
            detail="Order verification token is required.",
        )

    customer_id = current_customer["customer_id"]

    try:
        payload = decode_access_token(verification_token)

    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired order verification token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Validate the token's purpose and scope.
    if (
        payload.get("purpose") != "order_verification"
        or payload.get("sub") != customer_id
        or payload.get("order_id") != order_id
    ):
        raise HTTPException(
            status_code=403,
            detail="Order verification token is not valid for this order.",
        )

    try:
        order = get_order_by_id(order_id)

        # Do not reveal whether another customer's order exists.
        if (
            order is None
            or order["customer_id"] != customer_id
        ):
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        # Recheck ownership against the database.
        if not verify_order_ownership(
            order_id=order_id,
            customer_id=customer_id,
            customer_phone_last4=order["customer_phone_last4"],
        ):
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            )

        items = [
            OrderItemResponse(
                item_id=item["item_id"],
                product_name=item["product_name"],
                quantity=item["quantity"],
                unit_price_paisa=item["unit_price_paisa"],
            )
            for item in order.get("items", [])
        ]

        return OrderDetailResponse(
            order_id=order["order_id"],
            status=order["status"],
            total_amount_paisa=order["total_amount_paisa"],
            currency=order["currency"],
            delivery_address=order["delivery_address"],
            created_at=order["created_at"],
            updated_at=order["updated_at"],
            items=items,
        )

    except HTTPException:
        raise

    except sqlite3.Error:
        logger.exception("Database error while retrieving order details")

        raise HTTPException(
            status_code=503,
            detail="Order service is temporarily unavailable.",
        )
