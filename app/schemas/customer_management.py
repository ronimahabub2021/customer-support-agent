from pydantic import BaseModel, EmailStr, Field

# ============================================================
# CUSTOMER RESPONSE
# ============================================================


class CustomerResponse(BaseModel):
    customer_id: str
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: str
    updated_at: str


# ============================================================
# CUSTOMER LIST RESPONSE
# ============================================================


class CustomerListResponse(BaseModel):
    items: list[CustomerResponse]

    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


# ============================================================
# CUSTOMER STATUS UPDATE REQUEST
# ============================================================


class CustomerStatusUpdateRequest(BaseModel):
    is_active: bool


# ============================================================
# CUSTOMER STATUS UPDATE RESPONSE
# ============================================================


class CustomerStatusUpdateResponse(BaseModel):
    message: str
    customer: CustomerResponse
