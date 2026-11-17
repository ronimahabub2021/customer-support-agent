from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Customer's message",
    )

    session_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=36,
    )

    session_token: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Guest session authentication token",
    )


class ChatResponse(BaseModel):
    status: str
    reply: str
    session_id: str
    session_token: str | None = None


# Existing ChatRequest and ChatResponse remain unchanged.


class ChatHandoffRequest(BaseModel):
    session_id: str = Field(
        ...,
        min_length=1,
        max_length=36,
        description="Existing authenticated chat session ID",
    )

    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Customer's initial human support message",
    )

    session_token: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Required for guest session authentication",
    )

    @field_validator("session_id", "message")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty.")

        return value


class ChatHandoffResponse(BaseModel):
    status: str
    conversation_id: str
    session_id: str
    created: bool
    message: dict | None = None


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatHistoryResponse(BaseModel):
    session_id: str
    messages: list[ChatHistoryMessage]
