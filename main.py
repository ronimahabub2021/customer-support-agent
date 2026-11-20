from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.admin_auth import router as admin_auth_router
from app.api.admin_management import router as admin_management_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.customer_management import router as customer_management_router
from app.api.dashboard import router as dashboard_router
from app.api.order_management import router as order_management_router
from app.api.orders import router as orders_router
from app.api.support import router as support_router
from app.core.config import settings
from app.core.bootstrap import ensure_initial_admin
from app.core.rate_limit import limiter
from app.db.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.

    Initialize the SQLite database when the application starts.
    """
    init_db()
    ensure_initial_admin()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered E-commerce Customer Support API",
    version="1.0.0",
    lifespan=lifespan,
)


# Configure CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.CORS_ORIGINS.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Chat-Session-Token",
        "X-Order-Verification-Token",
    ],
)

# Register rate limiter
app.state.limiter = limiter

# Register rate limit exception handler
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler,
)


# Register API routers
app.include_router(chat_router)
app.include_router(auth_router)
app.include_router(orders_router)
app.include_router(admin_auth_router)
app.include_router(admin_management_router)
app.include_router(dashboard_router)
app.include_router(customer_management_router)
app.include_router(order_management_router)
app.include_router(support_router)


@app.get("/")
async def root():
    """
    Root endpoint.
    """
    return {
        "message": "ShopBD AI Support API is running!",
        "status": "success",
    }


@app.get("/health")
async def health_check():
    """
    Health check endpoint.
    """
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "environment": settings.APP_ENV,
    }
