import logging
import secrets
import sqlite3

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

from app.api.dependencies import get_optional_current_customer
from app.core.config import settings
from app.core.knowledge import load_business_knowledge
from app.core.model_router import generate_response
from app.core.prompts import build_customer_prompt
from app.core.rate_limit import limiter
from app.db.database import (
    create_session,
    create_support_conversation_with_message,
    get_recent_messages,
    get_session_customer_id,
    save_exchange,
    session_exists,
    verify_session_token,
)
from app.schemas.chat import (
    ChatHandoffRequest,
    ChatHandoffResponse,
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Customer Chat"])


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(settings.RATE_LIMIT_CHAT)
def chat(
    request: Request,
    chat_data: ChatRequest,
    current_customer: dict | None = Depends(get_optional_current_customer),
):
    # Step 1: Load business knowledge
    try:
        business_knowledge = load_business_knowledge()

    except (FileNotFoundError, ValueError):
        logger.exception("Business knowledge loading failed")

        raise HTTPException(
            status_code=500,
            detail="Business knowledge is not available.",
        )

    # Step 2: Create or authenticate session
    new_session_token = None

    try:
        if chat_data.session_id:
            session_id = chat_data.session_id

            if not session_exists(session_id):
                raise HTTPException(
                    status_code=404,
                    detail="Chat session not found.",
                )

            session_customer_id = get_session_customer_id(session_id)

            if current_customer:
                # Registered customer sessions require JWT ownership.
                if chat_data.session_token:
                    raise HTTPException(
                        status_code=400,
                        detail="Session token is not used for authenticated customer sessions.",
                    )

                if session_customer_id != current_customer["customer_id"]:
                    raise HTTPException(
                        status_code=403,
                        detail="You do not have access to this chat session.",
                    )

            else:
                # Guests may access only guest sessions with their session token.
                if session_customer_id is not None:
                    raise HTTPException(
                        status_code=403,
                        detail="Authentication is required for this chat session.",
                    )

                if not chat_data.session_token:
                    raise HTTPException(
                        status_code=403,
                        detail="Valid session token is required.",
                    )

                if not verify_session_token(
                    session_id,
                    chat_data.session_token,
                ):
                    raise HTTPException(
                        status_code=403,
                        detail="Invalid session credentials.",
                    )

        else:
            if current_customer:
                # Create a registered session.
                # The internal token is stored hashed; JWT authenticates future requests.
                internal_session_token = secrets.token_urlsafe(32)

                session_id = create_session(
                    session_token=internal_session_token,
                    customer_id=current_customer["customer_id"],
                )

            else:
                # Create a guest session.
                new_session_token = secrets.token_urlsafe(32)

                session_id = create_session(
                    session_token=new_session_token,
                )

        # Step 3: Load conversation history
        history = get_recent_messages(
            session_id=session_id,
            limit=10,
        )

    except HTTPException:
        raise

    except sqlite3.Error:
        logger.exception("Database error during session retrieval")

        raise HTTPException(
            status_code=503,
            detail="Chat service is temporarily unavailable.",
        )

    # Step 4: Build conversation context
    if history:
        previous_messages = "\n".join(
            f"{item['role']}: {item['content']}" for item in history
        )

        customer_message = (
            "Previous conversation history:\n"
            f"{previous_messages}\n\n"
            "Current customer message:\n"
            f"{chat_data.message}"
        )

    else:
        customer_message = chat_data.message

    # Step 5: Build AI prompt
    prompt = build_customer_prompt(
        business_knowledge=business_knowledge,
        customer_message=customer_message,
    )

    # Step 6: Generate AI response
    try:
        ai_response = generate_response(prompt)

        if not ai_response or not ai_response.strip():
            raise RuntimeError("AI returned an empty response.")

        ai_response = ai_response.strip()

    except Exception:
        logger.exception("AI response generation failed")

        raise HTTPException(
            status_code=503,
            detail="AI support is temporarily unavailable. Please try again later.",
        )

    # Step 7: Save messages atomically
    try:
        save_exchange(
            session_id=session_id,
            user_message=chat_data.message,
            assistant_message=ai_response,
        )

    except sqlite3.Error:
        logger.exception("Database error while saving chat exchange")

        raise HTTPException(
            status_code=503,
            detail="Chat service is temporarily unavailable.",
        )

    # Step 8: Return response
    return ChatResponse(
        status="success",
        reply=ai_response,
        session_id=session_id,
        session_token=new_session_token,
    )


@router.post(
    "/chat/handoff",
    response_model=ChatHandoffResponse,
)
@limiter.limit(settings.RATE_LIMIT_CHAT)
def chat_handoff(
    request: Request,
    handoff_data: ChatHandoffRequest,
    current_customer: dict | None = Depends(get_optional_current_customer),
):
    # Step 1: Verify that the chat session exists.
    try:
        session_id = handoff_data.session_id

        if not session_exists(session_id):
            raise HTTPException(
                status_code=404,
                detail="Chat session not found.",
            )

        # Step 2: Verify session ownership and authentication.
        session_customer_id = get_session_customer_id(session_id)

        if current_customer:
            # Registered customers must use their JWT.
            if handoff_data.session_token:
                raise HTTPException(
                    status_code=400,
                    detail="Session token is not used for authenticated customer sessions.",
                )

            if session_customer_id != current_customer["customer_id"]:
                raise HTTPException(
                    status_code=403,
                    detail="You do not have access to this chat session.",
                )

        else:
            # Guest customers must provide a valid session token.
            if session_customer_id is not None:
                raise HTTPException(
                    status_code=403,
                    detail="Authentication is required for this chat session.",
                )

            if not handoff_data.session_token:
                raise HTTPException(
                    status_code=403,
                    detail="Valid session token is required.",
                )

            if not verify_session_token(
                session_id,
                handoff_data.session_token,
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Invalid session credentials.",
                )

        # Step 3: Create support conversation and save initial message.
        result = create_support_conversation_with_message(
            session_id=session_id,
            initial_message=handoff_data.message,
        )

    except HTTPException:
        raise

    except sqlite3.Error:
        logger.exception("Database error during chat handoff.")

        raise HTTPException(
            status_code=503,
            detail="Support service is temporarily unavailable.",
        )

    # Step 4: Handle missing session.
    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Chat session not found.",
        )

    # Step 5: Return handoff response.
    conversation = result["conversation"]

    return ChatHandoffResponse(
        status="success",
        conversation_id=conversation["conversation_id"],
        session_id=session_id,
        created=result["created"],
        message=result.get("message"),
    )


@router.get(
    "/chat/history",
    response_model=ChatHistoryResponse,
)
@limiter.limit(settings.RATE_LIMIT_CHAT)
def get_chat_history(
    request: Request,
    session_id: str = Query(
        ...,
        min_length=1,
        max_length=36,
        description="Chat session ID",
    ),
    x_chat_session_token: str | None = Header(
        default=None,
        alias="X-Chat-Session-Token",
    ),
    current_customer: dict | None = Depends(get_optional_current_customer),
):
    """
    Retrieve recent messages from an authenticated chat session.

    Registered customers authenticate through their JWT.
    Guest customers authenticate through their session token.
    """

    try:
        # Step 1: Verify that the session exists.
        if not session_exists(session_id):
            raise HTTPException(
                status_code=404,
                detail="Chat session not found.",
            )

        # Step 2: Retrieve session ownership.
        session_customer_id = get_session_customer_id(session_id)

        if current_customer:
            # Registered customers must authenticate through their JWT.
            if x_chat_session_token:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Session token is not used for authenticated customer sessions."
                    ),
                )

            if session_customer_id != current_customer["customer_id"]:
                raise HTTPException(
                    status_code=403,
                    detail="You do not have access to this chat session.",
                )

        else:
            # Guests can access only guest sessions.
            if session_customer_id is not None:
                raise HTTPException(
                    status_code=403,
                    detail="Authentication is required for this chat session.",
                )

            if not x_chat_session_token:
                raise HTTPException(
                    status_code=403,
                    detail="Valid session token is required.",
                )

            if not verify_session_token(
                session_id,
                x_chat_session_token,
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Invalid session credentials.",
                )

        # Step 3: Retrieve recent conversation messages.
        messages = get_recent_messages(
            session_id=session_id,
            limit=10,
        )

        # Step 4: Return validated response.
        return ChatHistoryResponse(
            session_id=session_id,
            messages=[
                ChatHistoryMessage(
                    role=message["role"],
                    content=message["content"],
                )
                for message in messages
            ],
        )

    except HTTPException:
        raise

    except sqlite3.Error:
        logger.exception("Database error while retrieving chat history.")

        raise HTTPException(
            status_code=503,
            detail="Chat service is temporarily unavailable.",
        )
