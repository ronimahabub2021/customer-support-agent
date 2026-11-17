import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import require_admin_role
from app.db.database import get_dashboard_summary
from app.schemas.dashboard import DashboardSummaryResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/dashboard",
    tags=["Admin Dashboard"],
)


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    status_code=status.HTTP_200_OK,
)
def dashboard_summary(
    recent_limit: int = Query(default=5, ge=1, le=20),
    current_admin: dict = Depends(require_admin_role("admin", "super_admin")),
):
    """Return dashboard statistics for authorized admins."""

    try:
        return get_dashboard_summary(
            recent_limit=recent_limit,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except sqlite3.Error as exc:
        logger.exception(
            "Dashboard database query failed for admin_id=%s",
            current_admin["admin_id"],
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Dashboard service is temporarily unavailable.",
        ) from exc
