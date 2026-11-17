from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

# ============================================================
# PASSWORD HASHING CONFIGURATION
# ============================================================

password_hasher = PasswordHash.recommended()


# ============================================================
# HASH PASSWORD
# ============================================================


def hash_password(password: str) -> str:
    """
    Securely hash a plain-text password using Argon2.
    """

    if not isinstance(password, str) or not password:
        raise ValueError("Password cannot be empty.")

    return password_hasher.hash(password)


# ============================================================
# VERIFY PASSWORD
# ============================================================


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """
    Verify a plain-text password against its stored hash.
    """

    if (
        not isinstance(plain_password, str)
        or not plain_password
        or not isinstance(hashed_password, str)
        or not hashed_password
    ):
        return False

    try:
        return password_hasher.verify(
            plain_password,
            hashed_password,
        )
    except Exception:
        # Invalid or unsupported hash must not crash login.
        return False


# ============================================================
# JWT TOKEN GENERATION
# ============================================================


def create_access_token(
    data: dict,
    expires_delta: timedelta | None = None,
) -> str:

    if not data.get("sub"):
        raise ValueError("Token subject (sub) is required.")

    to_encode = data.copy()

    expire = datetime.now(UTC) + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    to_encode.update(
        {
            "exp": expire,
            "iat": datetime.now(UTC),
        }
    )

    secret_key = settings.JWT_SECRET_KEY.get_secret_value()

    if not secret_key:
        raise RuntimeError("JWT secret key is not configured.")

    return jwt.encode(
        to_encode,
        secret_key,
        algorithm=settings.JWT_ALGORITHM,
    )


# ============================================================
# JWT TOKEN VERIFICATION
# ============================================================


def decode_access_token(token: str) -> dict:

    secret_key = settings.JWT_SECRET_KEY.get_secret_value()

    if not secret_key:
        raise RuntimeError("JWT secret key is not configured.")

    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[settings.JWT_ALGORITHM],
            options={
                "require": ["exp", "sub"],
            },
        )

        return payload

    except jwt.InvalidTokenError as exc:
        raise ValueError("Invalid or expired access token.") from exc


def create_admin_access_token(admin_id: str) -> str:
    """Create a JWT specifically for admin authentication."""

    if not isinstance(admin_id, str) or not admin_id.strip():
        raise ValueError("Admin ID is required.")

    return create_access_token(
        data={
            "sub": admin_id.strip(),
            "purpose": "admin",
        }
    )
