"""Create the first super admin from environment variables (no Shell needed).

Used on hosting plans without a Shell or a persistent disk: the database is
empty after every restart, so the admin is re-created on each start-up.

Set INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD (min 12 chars) as secret
environment variables on the host. Nothing is created if they are not set.
"""

import logging
import os
import sqlite3

from app.core.security import hash_password
from app.db.database import create_admin

logger = logging.getLogger(__name__)


def ensure_initial_admin() -> None:
    email = os.getenv("INITIAL_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("INITIAL_ADMIN_PASSWORD", "")
    full_name = os.getenv("INITIAL_ADMIN_NAME", "Super Admin").strip() or "Super Admin"

    if not email or not password:
        return

    if len(password) < 12:
        logger.warning("INITIAL_ADMIN_PASSWORD is shorter than 12 characters; admin not created.")
        return

    try:
        create_admin(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="super_admin",
        )
        logger.info("Initial super admin created.")
    except sqlite3.IntegrityError:
        logger.info("Initial super admin already exists.")
    except Exception:
        logger.exception("Could not create the initial super admin.")
