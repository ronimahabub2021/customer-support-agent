from pydantic import BaseModel, EmailStr, Field

# ============================================================
# ADMIN LOGIN REQUEST
# ============================================================


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=1,
        max_length=128,
    )


# ============================================================
# ADMIN LOGIN RESPONSE
# ============================================================


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

    admin_id: str
    full_name: str
    email: EmailStr
    role: str


# ============================================================
# CURRENT ADMIN PROFILE RESPONSE
# ============================================================


class AdminProfileResponse(BaseModel):
    admin_id: str
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    created_at: str
