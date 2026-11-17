from pydantic import BaseModel, Field

# ============================================================
# ADMIN ORDER ITEM RESPONSE
# ============================================================


class AdminOrderItemResponse(BaseModel):
    item_id: str
    product_name: str
    quantity: int
    unit_price_paisa: int


# ============================================================
# ADMIN ORDER SUMMARY RESPONSE
# ============================================================


class AdminOrderSummaryResponse(BaseModel):
    order_id: str
    customer_id: str
    customer_name: str
    customer_email: str
    total_amount_paisa: int
    currency: str
    status: str
    created_at: str
    updated_at: str


# ============================================================
# ADMIN ORDER LIST RESPONSE
# ============================================================


class AdminOrderListResponse(BaseModel):
    items: list[AdminOrderSummaryResponse]

    total: int = Field(ge=0)

    limit: int = Field(ge=1, le=100)

    offset: int = Field(ge=0)


# ============================================================
# ADMIN ORDER DETAIL RESPONSE
# ============================================================


class AdminOrderDetailResponse(BaseModel):
    order_id: str
    customer_id: str
    customer_name: str
    customer_email: str
    total_amount_paisa: int
    currency: str
    status: str
    delivery_address: str
    created_at: str
    updated_at: str
    items: list[AdminOrderItemResponse]
