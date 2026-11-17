from pydantic import BaseModel, Field, field_validator


class OrderVerificationRequest(BaseModel):
    phone_last4: str = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Last four digits of the registered order phone number",
    )

    @field_validator("phone_last4")
    @classmethod
    def validate_phone_last4(cls, value: str) -> str:
        if not value.isascii() or not value.isdigit():
            raise ValueError("Phone digits must contain exactly four ASCII digits.")

        return value


class OrderVerificationResponse(BaseModel):
    message: str
    verification_token: str
    token_type: str = "bearer"
    expires_in: int


class OrderSummary(BaseModel):
    order_id: str
    status: str
    total_amount_paisa: int
    currency: str
    item_count: int
    created_at: str
    updated_at: str


class OrderListResponse(BaseModel):
    orders: list[OrderSummary]
    total: int


class OrderItemResponse(BaseModel):
    item_id: str
    product_name: str
    quantity: int
    unit_price_paisa: int


class OrderDetailResponse(BaseModel):
    order_id: str
    status: str
    total_amount_paisa: int
    currency: str
    delivery_address: str
    created_at: str
    updated_at: str
    items: list[OrderItemResponse]
