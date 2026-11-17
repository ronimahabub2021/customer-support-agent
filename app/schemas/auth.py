from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 2:
            raise ValueError("Full name must contain at least 2 characters.")

        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot contain only spaces.")

        return value


class RegisterResponse(BaseModel):
    message: str
    customer_id: str
    full_name: str
    email: EmailStr


# ============================================================
# CUSTOMER LOGIN
# ============================================================


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


# ============================================================
# CUSTOMER PROFILE
# ============================================================


class CustomerProfileResponse(BaseModel):
    customer_id: str
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: str
