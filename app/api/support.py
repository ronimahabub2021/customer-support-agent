import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.dependencies import require_admin_role
from app.db.database import (
    assign_support_conversation,
    create_audit_log,
    get_support_conversation,
    get_support_messages,
    list_support_conversations,
    save_support_message,
    update_support_conversation_priority,
    update_support_conversation_status,
)
from app.schemas.support import (
    SupportConversationAssignRequest,
    SupportConversationDetailResponse,
    SupportConversationListResponse,
    SupportConversationPriorityUpdateRequest,
    SupportConversationStatusUpdateRequest,
    SupportMessageCreateRequest,
    SupportMessageResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/support",
    tags=["Admin Support"],
)

# All endpoints require an authenticated admin.
# Super Admin access is handled by the existing RBAC dependency.
support_admin = require_admin_role("admin", "support")


# ============================================================
# HELPERS
# ============================================================


def _get_ip_address(request: Request) -> str | None:
    """Return the direct client IP address."""

    if request.client is None:
        return None

    return request.client.host


def _record_audit_log(
    admin_id: str,
    action: str,
    conversation_id: str,
    request: Request,
    details: dict | None = None,
) -> None:
    """Record support activity without breaking the primary operation."""

    try:
        create_audit_log(
            admin_id=admin_id,
            action=action,
            entity_type="chat",
            entity_id=conversation_id,
            details=details,
            ip_address=_get_ip_address(request),
        )

    except Exception:
        logger.exception(
            "Support audit logging failed: action=%s admin_id=%s",
            action,
            admin_id,
        )


def _handle_database_error(exc: sqlite3.Error) -> None:
    """Return a safe response for database failures."""

    logger.exception("Support database operation failed.")

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="A database error occurred while processing the support request.",
    ) from exc


def _get_conversation_or_404(conversation_id: str) -> dict:
    """Retrieve a conversation or return HTTP 404."""

    try:
        conversation = get_support_conversation(conversation_id)

    except sqlite3.Error as exc:
        _handle_database_error(exc)

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support conversation not found.",
        )

    return conversation


# ============================================================
# 1. LIST SUPPORT CONVERSATIONS
# ============================================================


@router.get(
    "/conversations",
    response_model=SupportConversationListResponse,
)
def list_support_conversations_endpoint(
    status_filter: str | None = Query(
        default=None,
        alias="status",
    ),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_admin: dict = Depends(support_admin),
):
    """List support conversations."""

    try:
        conversations = list_support_conversations(
            status=status_filter,
            limit=limit,
            offset=offset,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        _handle_database_error(exc)

    return {
        "items": conversations,
        "limit": limit,
        "offset": offset,
    }


# ============================================================
# 2. GET SUPPORT CONVERSATION DETAILS
# ============================================================


@router.get(
    "/conversations/{conversation_id}",
    response_model=SupportConversationDetailResponse,
)
def get_support_conversation_endpoint(
    conversation_id: str,
    current_admin: dict = Depends(support_admin),
):
    """Get conversation details with its latest 100 messages."""

    conversation = _get_conversation_or_404(conversation_id)

    try:
        messages = get_support_messages(
            conversation_id=conversation_id,
            limit=100,
            offset=0,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        _handle_database_error(exc)

    return {
        **conversation,
        "messages": messages,
    }


# ============================================================
# 3. GET SUPPORT MESSAGES
# ============================================================


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[SupportMessageResponse],
)
def get_support_messages_endpoint(
    conversation_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_admin: dict = Depends(support_admin),
):
    """Retrieve support messages."""

    _get_conversation_or_404(conversation_id)

    try:
        return get_support_messages(
            conversation_id=conversation_id,
            limit=limit,
            offset=offset,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        _handle_database_error(exc)


# ============================================================
# 4. SEND ADMIN REPLY
# ============================================================


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=SupportMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_support_message_endpoint(
    conversation_id: str,
    payload: SupportMessageCreateRequest,
    request: Request,
    current_admin: dict = Depends(support_admin),
):
    """Send a reply using the authenticated admin identity."""

    admin_id = current_admin["admin_id"]

    _get_conversation_or_404(conversation_id)

    try:
        message = save_support_message(
            conversation_id=conversation_id,
            sender_type="admin",
            content=payload.content,
            sender_admin_id=admin_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        _handle_database_error(exc)

    if message is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support conversation not found.",
        )

    _record_audit_log(
        admin_id=admin_id,
        action="support_message_sent",
        conversation_id=conversation_id,
        request=request,
        details={
            "sender_type": "admin",
            "message_id": message["message_id"],
        },
    )

    return message


# ============================================================
# 5. ASSIGN SUPPORT CONVERSATION
# ============================================================


@router.patch(
    "/conversations/{conversation_id}/assign",
    response_model=SupportConversationDetailResponse,
)
def assign_support_conversation_endpoint(
    conversation_id: str,
    payload: SupportConversationAssignRequest,
    request: Request,
    current_admin: dict = Depends(support_admin),
):
    """Assign a conversation to an active admin."""

    _get_conversation_or_404(conversation_id)

    try:
        updated = assign_support_conversation(
            conversation_id=conversation_id,
            admin_id=payload.admin_id.strip(),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        _handle_database_error(exc)

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The specified admin does not exist or is inactive.",
        )

    _record_audit_log(
        admin_id=current_admin["admin_id"],
        action="support_conversation_assigned",
        conversation_id=conversation_id,
        request=request,
        details={
            "assigned_admin_id": payload.admin_id.strip(),
        },
    )

    return {
        **updated,
        "messages": [],
    }


# ============================================================
# 6. UPDATE SUPPORT CONVERSATION STATUS
# ============================================================


@router.patch(
    "/conversations/{conversation_id}/status",
    response_model=SupportConversationDetailResponse,
)
def update_support_status_endpoint(
    conversation_id: str,
    payload: SupportConversationStatusUpdateRequest,
    request: Request,
    current_admin: dict = Depends(support_admin),
):
    """Update conversation status."""

    previous = _get_conversation_or_404(conversation_id)

    try:
        updated = update_support_conversation_status(
            conversation_id=conversation_id,
            status=payload.status,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        _handle_database_error(exc)

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support conversation not found.",
        )

    _record_audit_log(
        admin_id=current_admin["admin_id"],
        action="support_conversation_status_updated",
        conversation_id=conversation_id,
        request=request,
        details={
            "old_status": previous["status"],
            "new_status": updated["status"],
        },
    )

    return {
        **updated,
        "messages": [],
    }


# ============================================================
# 7. UPDATE SUPPORT CONVERSATION PRIORITY
# ============================================================


@router.patch(
    "/conversations/{conversation_id}/priority",
    response_model=SupportConversationDetailResponse,
)
def update_support_priority_endpoint(
    conversation_id: str,
    payload: SupportConversationPriorityUpdateRequest,
    request: Request,
    current_admin: dict = Depends(support_admin),
):
    """Update conversation priority."""

    previous = _get_conversation_or_404(conversation_id)

    try:
        updated = update_support_conversation_priority(
            conversation_id=conversation_id,
            priority=payload.priority,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        _handle_database_error(exc)

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support conversation not found.",
        )

    _record_audit_log(
        admin_id=current_admin["admin_id"],
        action="support_conversation_priority_updated",
        conversation_id=conversation_id,
        request=request,
        details={
            "old_priority": previous["priority"],
            "new_priority": updated["priority"],
        },
    )

    return {
        **updated,
        "messages": [],
    }
