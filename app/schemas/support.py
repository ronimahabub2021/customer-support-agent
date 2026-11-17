from typing import Literal

from pydantic import BaseModel, Field, field_validator

# ============================================================
# SUPPORT REQUEST SCHEMAS
# ============================================================


class SupportMessageCreateRequest(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=5000,
    )

    @field_validator("content")
    @classmethod
    def validate_content_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot be empty.")

        return value


class SupportConversationAssignRequest(BaseModel):
    admin_id: str = Field(min_length=1)


class SupportConversationStatusUpdateRequest(BaseModel):
    status: Literal[
        "open",
        "pending",
        "resolved",
        "closed",
    ]


class SupportConversationPriorityUpdateRequest(BaseModel):
    priority: Literal[
        "low",
        "normal",
        "high",
        "urgent",
    ]


# ============================================================
# SUPPORT RESPONSE SCHEMAS
# ============================================================


class SupportMessageResponse(BaseModel):
    message_id: str
    conversation_id: str
    sender_type: Literal[
        "customer",
        "admin",
        "system",
    ]
    sender_admin_id: str | None = None
    content: str
    created_at: str


class SupportConversationSummaryResponse(BaseModel):
    conversation_id: str
    session_id: str

    customer_id: str | None = None
    customer_name: str | None = None

    assigned_admin_id: str | None = None
    assigned_admin_name: str | None = None

    status: Literal[
        "open",
        "pending",
        "resolved",
        "closed",
    ]

    priority: Literal[
        "low",
        "normal",
        "high",
        "urgent",
    ]

    created_at: str
    updated_at: str
    resolved_at: str | None = None
    closed_at: str | None = None


class SupportConversationListResponse(BaseModel):
    items: list[SupportConversationSummaryResponse]
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


class SupportConversationDetailResponse(BaseModel):
    conversation_id: str
    session_id: str

    customer_id: str | None = None
    customer_name: str | None = None

    assigned_admin_id: str | None = None

    status: Literal[
        "open",
        "pending",
        "resolved",
        "closed",
    ]

    priority: Literal[
        "low",
        "normal",
        "high",
        "urgent",
    ]

    created_at: str
    updated_at: str
    resolved_at: str | None = None
    closed_at: str | None = None

    messages: list[SupportMessageResponse] = Field(default_factory=list)
