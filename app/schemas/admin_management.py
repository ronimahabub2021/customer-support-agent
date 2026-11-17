from typing import Literal

from pydantic import BaseModel, EmailStr, Field

# ============================================================
# ADMIN CREATE REQUEST
# ============================================================


class AdminCreateRequest(BaseModel):
    full_name: str = Field(
        min_length=2,
        max_length=100,
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128,
    )

    role: Literal[
        "super_admin",
        "admin",
        "support",
    ] = "support"


# ============================================================
# ADMIN UPDATE REQUEST
# ============================================================


class AdminUpdateRequest(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
    )

    email: EmailStr | None = None

    role: (
        Literal[
            "super_admin",
            "admin",
            "support",
        ]
        | None
    ) = None

    is_active: bool | None = None


# ============================================================
# ADMIN RESPONSE
# ============================================================


class AdminResponse(BaseModel):
    admin_id: str
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    created_at: str
    updated_at: str


# ============================================================
# ADMIN LIST RESPONSE
# ============================================================


class AdminListResponse(BaseModel):
    items: list[AdminResponse]

    total: int = Field(
        ge=0,
    )

    limit: int = Field(
        ge=1,
    )

    offset: int = Field(
        ge=0,
    )
