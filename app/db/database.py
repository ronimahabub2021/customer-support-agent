import hashlib
import hmac
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.core.config import BASE_DIR, settings

# ============================================================
# DATABASE CONFIGURATION
# ============================================================

DB_PATH = Path(settings.DB_PATH)

if not DB_PATH.is_absolute():
    DB_PATH = BASE_DIR / DB_PATH


# ============================================================
# CONSTANTS
# ============================================================

ALLOWED_ADMIN_ROLES = {
    "super_admin",
    "admin",
    "support",
}

ALLOWED_AUDIT_ENTITY_TYPES = {
    "admin",
    "customer",
    "order",
    "chat",
    "system",
}

ORDER_STATUSES = {
    "pending",
    "confirmed",
    "processing",
    "shipped",
    "delivered",
    "cancelled",
}

ORDER_STATUS_TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


# ============================================================
# TIMESTAMP
# ============================================================


def current_timestamp() -> str:
    """Return current UTC timestamp."""
    return datetime.now(UTC).isoformat()


# ============================================================
# DATABASE CONNECTION
# ============================================================


@contextmanager
def get_db_connection():
    """Create and safely close a SQLite connection."""

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        str(DB_PATH),
        timeout=10,
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ============================================================
# DATABASE INITIALIZATION & MIGRATIONS
# ============================================================


def init_db() -> None:
    """Create tables and safely migrate existing databases."""

    with get_db_connection() as connection:
        # ----------------------------------------------------
        # 1. CUSTOMERS
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,

                full_name TEXT NOT NULL
                    CHECK (length(trim(full_name)) > 0),

                email TEXT NOT NULL COLLATE NOCASE UNIQUE
                    CHECK (length(trim(email)) > 0),

                password_hash TEXT NOT NULL,

                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1)),

                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        # ----------------------------------------------------
        # 2. ADMINS
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS admins (
                admin_id TEXT PRIMARY KEY,

                full_name TEXT NOT NULL
                    CHECK (length(trim(full_name)) > 0),

                email TEXT NOT NULL COLLATE NOCASE UNIQUE
                    CHECK (length(trim(email)) > 0),

                password_hash TEXT NOT NULL,

                role TEXT NOT NULL DEFAULT 'admin'
                    CHECK (
                        role IN (
                            'super_admin',
                            'admin',
                            'support'
                        )
                    ),

                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1)),

                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        # ----------------------------------------------------
        # 3. ADMIN AUDIT LOGS
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_audit_logs (
                log_id TEXT PRIMARY KEY,

                admin_id TEXT NOT NULL
                    REFERENCES admins(admin_id)
                    ON DELETE RESTRICT,

                action TEXT NOT NULL
                    CHECK (length(trim(action)) > 0),

                entity_type TEXT NOT NULL
                    CHECK (
                        entity_type IN (
                            'admin',
                            'customer',
                            'order',
                            'chat',
                            'system'
                        )
                    ),

                entity_id TEXT,

                details_json TEXT NOT NULL DEFAULT '{}',

                ip_address TEXT,

                created_at TEXT NOT NULL
            )
            """
        )

        # ----------------------------------------------------
        # 4. CHAT SESSIONS
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_sessions (
                session_id TEXT PRIMARY KEY,

                customer_id TEXT
                    REFERENCES customers(customer_id)
                    ON DELETE SET NULL,

                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,

                token_hash TEXT
            )
            """
        )

        # ----------------------------------------------------
        # 5. CHAT MESSAGES
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                session_id TEXT NOT NULL,

                role TEXT NOT NULL
                    CHECK (role IN ('user', 'assistant')),

                content TEXT NOT NULL,

                created_at TEXT NOT NULL,

                FOREIGN KEY (session_id)
                    REFERENCES chat_sessions(session_id)
                    ON DELETE CASCADE
            )
            """
        )

        # ----------------------------------------------------
        # 6. BACKWARD-COMPATIBLE MIGRATIONS
        # ----------------------------------------------------

        session_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(chat_sessions)").fetchall()
        }

        if "token_hash" not in session_columns:
            connection.execute(
                """
                ALTER TABLE chat_sessions
                ADD COLUMN token_hash TEXT
                """
            )

        if "customer_id" not in session_columns:
            connection.execute(
                """
                ALTER TABLE chat_sessions
                ADD COLUMN customer_id TEXT
                    REFERENCES customers(customer_id)
                    ON DELETE SET NULL
                """
            )

        # ----------------------------------------------------
        # 7. ORDERS
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,

                customer_id TEXT NOT NULL
                    REFERENCES customers(customer_id)
                    ON DELETE RESTRICT,

                customer_phone_last4 TEXT NOT NULL
                    CHECK (
                        length(customer_phone_last4) = 4
                        AND customer_phone_last4 NOT GLOB '*[^0-9]*'
                    ),

                total_amount_paisa INTEGER NOT NULL
                    CHECK (total_amount_paisa >= 0),

                currency TEXT NOT NULL DEFAULT 'BDT',

                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (
                        status IN (
                            'pending',
                            'confirmed',
                            'processing',
                            'shipped',
                            'delivered',
                            'cancelled'
                        )
                    ),

                delivery_address TEXT NOT NULL
                    CHECK (length(trim(delivery_address)) > 0),

                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        # ----------------------------------------------------
        # 8. ORDER ITEMS
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS order_items (
                item_id TEXT PRIMARY KEY,

                order_id TEXT NOT NULL
                    REFERENCES orders(order_id)
                    ON DELETE CASCADE,

                product_name TEXT NOT NULL
                    CHECK (length(trim(product_name)) > 0),

                quantity INTEGER NOT NULL
                    CHECK (quantity > 0),

                unit_price_paisa INTEGER NOT NULL
                    CHECK (unit_price_paisa >= 0)
            )
            """
        )

        # ----------------------------------------------------
        # 9. SUPPORT CONVERSATIONS
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS support_conversations (
                conversation_id TEXT PRIMARY KEY,

                session_id TEXT NOT NULL UNIQUE
                    REFERENCES chat_sessions(session_id)
                    ON DELETE CASCADE,

                assigned_admin_id TEXT
                    REFERENCES admins(admin_id)
                    ON DELETE SET NULL,

                status TEXT NOT NULL DEFAULT 'open'
                    CHECK (
                        status IN (
                            'open',
                            'pending',
                            'resolved',
                            'closed'
                        )
                    ),

                priority TEXT NOT NULL DEFAULT 'normal'
                    CHECK (
                        priority IN (
                            'low',
                            'normal',
                            'high',
                            'urgent'
                        )
                    ),

                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,

                resolved_at TEXT,
                closed_at TEXT
            )
            """
        )

        # ----------------------------------------------------
        # 10. SUPPORT MESSAGES
        # ----------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS support_messages (
                message_id TEXT PRIMARY KEY,

                conversation_id TEXT NOT NULL
                    REFERENCES support_conversations(conversation_id)
                    ON DELETE CASCADE,

                sender_type TEXT NOT NULL
                    CHECK (
                        sender_type IN (
                            'customer',
                            'admin',
                            'system'
                        )
                    ),

                sender_admin_id TEXT
                    REFERENCES admins(admin_id)
                    ON DELETE RESTRICT,

                content TEXT NOT NULL
                    CHECK (length(trim(content)) > 0),

                created_at TEXT NOT NULL,

                CHECK (
                    (
                        sender_type = 'admin'
                        AND sender_admin_id IS NOT NULL
                    )
                    OR
                    (
                        sender_type IN ('customer', 'system')
                        AND sender_admin_id IS NULL
                    )
                )
            )
            """
        )

        # ----------------------------------------------------
        # 11. PERFORMANCE INDEXES
        # ----------------------------------------------------

        indexes = [
            # Original chat indexes
            """
            CREATE INDEX IF NOT EXISTS
                idx_chat_messages_session_id
            ON chat_messages(session_id, id)
            """,
            """
            CREATE INDEX IF NOT EXISTS
                idx_chat_sessions_customer_id
            ON chat_sessions(customer_id, updated_at)
            """,
            # Original order indexes
            """
            CREATE INDEX IF NOT EXISTS
                idx_orders_customer_id
            ON orders(customer_id, created_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS
                idx_order_items_order_id
            ON order_items(order_id)
            """,
            """
            CREATE INDEX IF NOT EXISTS
                idx_orders_status_created
            ON orders(status, created_at)
            """,
            # Original audit indexes
            """
            CREATE INDEX IF NOT EXISTS
                idx_admin_audit_logs_admin_created
            ON admin_audit_logs(admin_id, created_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS
                idx_admin_audit_logs_entity
            ON admin_audit_logs(entity_type, entity_id)
            """,
            # New support conversation indexes
            """
            CREATE INDEX IF NOT EXISTS
                idx_support_conversations_status_updated
            ON support_conversations(status, updated_at)
            """,
            """
            CREATE INDEX IF NOT EXISTS
                idx_support_conversations_assigned_status
            ON support_conversations(
                assigned_admin_id,
                status,
                updated_at
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS
                idx_support_conversations_priority_status
            ON support_conversations(
                priority,
                status,
                updated_at
            )
            """,
            # New support message index
            """
            CREATE INDEX IF NOT EXISTS
                idx_support_messages_conversation_created
            ON support_messages(conversation_id, created_at)
            """,
        ]

        for statement in indexes:
            connection.execute(statement)


# ============================================================
# CUSTOMER MANAGEMENT
# ============================================================


def create_customer(
    full_name: str,
    email: str,
    password_hash: str,
) -> str:
    """Create a registered customer."""

    if not isinstance(full_name, str) or not full_name.strip():
        raise ValueError("Customer name cannot be empty.")

    if not isinstance(email, str) or not email.strip():
        raise ValueError("Customer email cannot be empty.")

    if not isinstance(password_hash, str) or not password_hash.strip():
        raise ValueError("Password hash cannot be empty.")

    customer_id = str(uuid4())
    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO customers (
                customer_id,
                full_name,
                email,
                password_hash,
                is_active,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                full_name.strip(),
                email.strip().lower(),
                password_hash,
                1,
                timestamp,
                timestamp,
            ),
        )

    return customer_id


def get_customer_by_email(email: str) -> dict | None:
    """Find a customer using email."""

    if not isinstance(email, str) or not email.strip():
        return None

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT
                customer_id,
                full_name,
                email,
                password_hash,
                is_active,
                created_at,
                updated_at
            FROM customers
            WHERE email = ?
            """,
            (email.strip().lower(),),
        ).fetchone()

    return dict(row) if row else None


def get_customer_by_id(customer_id: str) -> dict | None:
    """Find a customer using customer ID."""

    if not isinstance(customer_id, str) or not customer_id.strip():
        return None

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT
                customer_id,
                full_name,
                email,
                password_hash,
                is_active,
                created_at,
                updated_at
            FROM customers
            WHERE customer_id = ?
            """,
            (customer_id.strip(),),
        ).fetchone()

    return dict(row) if row else None


# ============================================================
# SESSION MANAGEMENT
# ============================================================


def create_session(
    session_token: str,
    customer_id: str | None = None,
) -> str:
    """Create a guest or registered customer session."""

    if not isinstance(session_token, str) or not session_token.strip():
        raise ValueError("Session token cannot be empty.")

    if customer_id is not None:
        if not isinstance(customer_id, str) or not customer_id.strip():
            raise ValueError("Customer ID cannot be empty.")

        customer_id = customer_id.strip()

    session_id = str(uuid4())

    timestamp = current_timestamp()

    token_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO chat_sessions (
                session_id,
                customer_id,
                created_at,
                updated_at,
                token_hash
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session_id,
                customer_id,
                timestamp,
                timestamp,
                token_hash,
            ),
        )

    return session_id


def session_exists(session_id: str) -> bool:
    """Check whether a session exists."""

    if not isinstance(session_id, str) or not session_id.strip():
        return False

    with get_db_connection() as connection:
        result = connection.execute(
            """
            SELECT 1
            FROM chat_sessions
            WHERE session_id = ?
            """,
            (session_id.strip(),),
        ).fetchone()

    return result is not None


def get_session_customer_id(session_id: str) -> str | None:
    """Return the customer ID associated with a session."""

    if not isinstance(session_id, str) or not session_id.strip():
        return None

    with get_db_connection() as connection:
        result = connection.execute(
            """
            SELECT customer_id
            FROM chat_sessions
            WHERE session_id = ?
            """,
            (session_id.strip(),),
        ).fetchone()

    if result is None:
        return None

    return result["customer_id"]


def verify_session_token(
    session_id: str,
    session_token: str,
) -> bool:
    """Verify guest session ownership."""

    if (
        not isinstance(session_id, str)
        or not session_id.strip()
        or not isinstance(session_token, str)
        or not session_token
    ):
        return False

    supplied_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()

    with get_db_connection() as connection:
        result = connection.execute(
            """
            SELECT token_hash
            FROM chat_sessions
            WHERE session_id = ?
            """,
            (session_id.strip(),),
        ).fetchone()

    if result is None or not result["token_hash"]:
        return False

    return hmac.compare_digest(
        result["token_hash"],
        supplied_hash,
    )


# ============================================================
# MESSAGE MANAGEMENT
# ============================================================


def save_message(
    session_id: str,
    role: str,
    content: str,
) -> None:
    """Save a customer or assistant message."""

    if not isinstance(role, str) or role not in {"user", "assistant"}:
        raise ValueError("Role must be user or assistant.")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content cannot be empty.")

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO chat_messages (
                session_id,
                role,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                session_id.strip(),
                role,
                content.strip(),
                timestamp,
            ),
        )

        connection.execute(
            """
            UPDATE chat_sessions
            SET updated_at = ?
            WHERE session_id = ?
            """,
            (timestamp, session_id.strip()),
        )


def get_recent_messages(
    session_id: str,
    limit: int = 10,
) -> list[dict]:
    """Return recent messages in chronological order."""

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    with get_db_connection() as connection:
        rows = connection.execute(
            """
            SELECT role, content
            FROM (
                SELECT id, role, content
                FROM chat_messages
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
            )
            ORDER BY id ASC
            """,
            (session_id.strip(), limit),
        ).fetchall()

    return [
        {
            "role": row["role"],
            "content": row["content"],
        }
        for row in rows
    ]


# ============================================================
# ATOMIC MESSAGE EXCHANGE
# ============================================================


def save_exchange(
    session_id: str,
    user_message: str,
    assistant_message: str,
) -> None:
    """Save both messages atomically."""

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("Customer message cannot be empty.")

    if not isinstance(assistant_message, str) or not assistant_message.strip():
        raise ValueError("Assistant message cannot be empty.")

    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO chat_messages (
                session_id,
                role,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                session_id.strip(),
                "user",
                user_message.strip(),
                timestamp,
            ),
        )

        connection.execute(
            """
            INSERT INTO chat_messages (
                session_id,
                role,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                session_id.strip(),
                "assistant",
                assistant_message.strip(),
                timestamp,
            ),
        )

        connection.execute(
            """
            UPDATE chat_sessions
            SET updated_at = ?
            WHERE session_id = ?
            """,
            (timestamp, session_id.strip()),
        )


# ============================================================
# ORDER HELPERS
# ============================================================


def _fetch_order_with_items(
    connection,
    order_id: str,
) -> dict | None:
    """Fetch an order and its associated items."""

    order = connection.execute(
        """
        SELECT *
        FROM orders
        WHERE order_id = ?
        """,
        (order_id,),
    ).fetchone()

    if order is None:
        return None

    items = connection.execute(
        """
        SELECT
            item_id,
            product_name,
            quantity,
            unit_price_paisa
        FROM order_items
        WHERE order_id = ?
        ORDER BY rowid ASC
        """,
        (order_id,),
    ).fetchall()

    result = dict(order)

    result["items"] = [dict(item) for item in items]

    return result


# ============================================================
# ORDER MANAGEMENT
# ============================================================


def list_admin_orders(
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
    search: str | None = None,
) -> dict:
    """List orders for authorized admin management."""

    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("Offset must be a non-negative integer.")

    if status is not None:
        if not isinstance(status, str):
            raise ValueError("Invalid order status.")

        status = status.strip().lower()

        if status not in ORDER_STATUSES:
            raise ValueError("Invalid order status.")

    if search is not None:
        if not isinstance(search, str):
            raise ValueError("Search must be a string.")

        search = search.strip()

        if len(search) > 200:
            raise ValueError("Search cannot exceed 200 characters.")

    conditions = []
    parameters = []

    if status is not None:
        conditions.append("o.status = ?")
        parameters.append(status)

    if search:
        escaped_search = (
            search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )

        conditions.append(
            """
            (
                o.order_id LIKE ? ESCAPE '\\'
                OR c.full_name LIKE ? ESCAPE '\\'
                OR c.email LIKE ? ESCAPE '\\'
            )
            """
        )

        search_pattern = f"%{escaped_search}%"
        parameters.extend([search_pattern, search_pattern, search_pattern])

    where_clause = ""

    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    with get_db_connection() as connection:
        total = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM orders AS o
            INNER JOIN customers AS c
                ON c.customer_id = o.customer_id
            {where_clause}
            """,
            parameters,
        ).fetchone()[0]

        rows = connection.execute(
            f"""
            SELECT
                o.order_id,
                o.customer_id,
                c.full_name AS customer_name,
                c.email AS customer_email,
                o.total_amount_paisa,
                o.currency,
                o.status,
                o.created_at,
                o.updated_at
            FROM orders AS o
            INNER JOIN customers AS c
                ON c.customer_id = o.customer_id
            {where_clause}
            ORDER BY o.created_at DESC, o.rowid DESC
            LIMIT ? OFFSET ?
            """,
            (*parameters, limit, offset),
        ).fetchall()

    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def get_admin_order_details(order_id: str) -> dict | None:
    """Get an order with safe customer information and its items."""

    if not isinstance(order_id, str) or not order_id.strip():
        raise ValueError("Order ID cannot be empty.")

    order_id = order_id.strip()

    with get_db_connection() as connection:
        order = connection.execute(
            """
            SELECT
                o.order_id,
                o.customer_id,
                c.full_name AS customer_name,
                c.email AS customer_email,
                o.total_amount_paisa,
                o.currency,
                o.status,
                o.delivery_address,
                o.created_at,
                o.updated_at
            FROM orders AS o
            INNER JOIN customers AS c
                ON c.customer_id = o.customer_id
            WHERE o.order_id = ?
            """,
            (order_id,),
        ).fetchone()

        if order is None:
            return None

        items = connection.execute(
            """
            SELECT
                item_id,
                product_name,
                quantity,
                unit_price_paisa
            FROM order_items
            WHERE order_id = ?
            ORDER BY rowid ASC
            """,
            (order_id,),
        ).fetchall()

    result = dict(order)
    result["items"] = [dict(item) for item in items]

    return result


def create_order(
    customer_id: str,
    customer_phone_last4: str,
    total_amount_paisa: int,
    delivery_address: str,
    items: list[dict],
    currency: str = "BDT",
) -> str:
    """Create an order and its items atomically."""

    if not isinstance(customer_id, str) or not customer_id.strip():
        raise ValueError("Customer ID cannot be empty.")

    if (
        not isinstance(customer_phone_last4, str)
        or len(customer_phone_last4) != 4
        or not customer_phone_last4.isascii()
        or not customer_phone_last4.isdigit()
    ):
        raise ValueError("Phone number must contain exactly 4 digits.")

    if (
        isinstance(total_amount_paisa, bool)
        or not isinstance(total_amount_paisa, int)
        or total_amount_paisa < 0
    ):
        raise ValueError("Total amount must be a non-negative integer.")

    if not isinstance(delivery_address, str) or not delivery_address.strip():
        raise ValueError("Delivery address cannot be empty.")

    if (
        not isinstance(currency, str)
        or len(currency.strip()) != 3
        or not currency.strip().isalpha()
        or not currency.strip().isascii()
    ):
        raise ValueError("Currency must be a 3-letter currency code.")

    if not isinstance(items, list) or not items:
        raise ValueError("An order must contain at least one item.")

    validated_items = []

    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Each order item must be a dictionary.")

        product_name = item.get("product_name")
        quantity = item.get("quantity")
        unit_price_paisa = item.get("unit_price_paisa")

        if not isinstance(product_name, str) or not product_name.strip():
            raise ValueError("Product name cannot be empty.")

        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("Quantity must be a positive integer.")

        if (
            isinstance(unit_price_paisa, bool)
            or not isinstance(unit_price_paisa, int)
            or unit_price_paisa < 0
        ):
            raise ValueError("Unit price must be a non-negative integer.")

        validated_items.append(
            {
                "product_name": product_name.strip(),
                "quantity": quantity,
                "unit_price_paisa": unit_price_paisa,
            }
        )

    order_id = str(uuid4())
    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO orders (
                order_id,
                customer_id,
                customer_phone_last4,
                total_amount_paisa,
                currency,
                status,
                delivery_address,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                customer_id.strip(),
                customer_phone_last4,
                total_amount_paisa,
                currency.strip().upper(),
                "pending",
                delivery_address.strip(),
                timestamp,
                timestamp,
            ),
        )

        for item in validated_items:
            connection.execute(
                """
                INSERT INTO order_items (
                    item_id,
                    order_id,
                    product_name,
                    quantity,
                    unit_price_paisa
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    order_id,
                    item["product_name"],
                    item["quantity"],
                    item["unit_price_paisa"],
                ),
            )

    return order_id


def get_order_by_id(order_id: str) -> dict | None:
    """Get an order with its items."""

    if not isinstance(order_id, str) or not order_id.strip():
        return None

    with get_db_connection() as connection:
        return _fetch_order_with_items(
            connection,
            order_id.strip(),
        )


def get_customer_orders(
    customer_id: str,
    limit: int = 20,
) -> list[dict]:
    """Get recent orders belonging to a customer."""

    if not isinstance(customer_id, str) or not customer_id.strip():
        return []

    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    with get_db_connection() as connection:
        rows = connection.execute(
            """
            SELECT order_id
            FROM orders
            WHERE customer_id = ?
            ORDER BY created_at DESC, rowid DESC
            LIMIT ?
            """,
            (customer_id.strip(), limit),
        ).fetchall()

        orders = []

        for row in rows:
            order = _fetch_order_with_items(
                connection,
                row["order_id"],
            )

            if order is not None:
                orders.append(order)

    return orders


def update_order_status(
    order_id: str,
    new_status: str,
) -> bool:
    """Update order status using allowed transitions."""

    if not isinstance(order_id, str) or not order_id.strip():
        raise ValueError("Order ID cannot be empty.")

    if not isinstance(new_status, str):
        raise ValueError("Invalid order status.")

    new_status = new_status.strip().lower()

    if new_status not in ORDER_STATUSES:
        raise ValueError("Invalid order status.")

    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        order = connection.execute(
            """
            SELECT status
            FROM orders
            WHERE order_id = ?
            """,
            (order_id.strip(),),
        ).fetchone()

        if order is None:
            return False

        current_status = order["status"]

        if current_status == new_status:
            return True

        allowed_transitions = ORDER_STATUS_TRANSITIONS[current_status]

        if new_status not in allowed_transitions:
            raise ValueError(
                f"Cannot change order status from {current_status} to {new_status}."
            )

        connection.execute(
            """
            UPDATE orders
            SET
                status = ?,
                updated_at = ?
            WHERE order_id = ?
            """,
            (
                new_status,
                timestamp,
                order_id.strip(),
            ),
        )

    return True


def verify_order_ownership(
    order_id: str,
    customer_id: str,
    customer_phone_last4: str,
) -> bool:
    """Verify ownership using customer ID and phone digits."""

    if (
        not isinstance(order_id, str)
        or not order_id.strip()
        or not isinstance(customer_id, str)
        or not customer_id.strip()
        or not isinstance(customer_phone_last4, str)
        or len(customer_phone_last4) != 4
        or not customer_phone_last4.isascii()
        or not customer_phone_last4.isdigit()
    ):
        return False

    with get_db_connection() as connection:
        order = connection.execute(
            """
            SELECT customer_id, customer_phone_last4
            FROM orders
            WHERE order_id = ?
            """,
            (order_id.strip(),),
        ).fetchone()

    if order is None:
        return False

    customer_matches = hmac.compare_digest(
        order["customer_id"],
        customer_id.strip(),
    )

    phone_matches = hmac.compare_digest(
        order["customer_phone_last4"],
        customer_phone_last4,
    )

    return customer_matches and phone_matches


# ============================================================
# ADMIN MANAGEMENT
# ============================================================


def create_admin(
    full_name: str,
    email: str,
    password_hash: str,
    role: str = "admin",
) -> str:
    """Create a new admin account."""

    if not isinstance(full_name, str) or not full_name.strip():
        raise ValueError("Admin name cannot be empty.")

    if not isinstance(email, str) or not email.strip():
        raise ValueError("Admin email cannot be empty.")

    if not isinstance(password_hash, str) or not password_hash.strip():
        raise ValueError("Password hash cannot be empty.")

    if not isinstance(role, str) or role not in ALLOWED_ADMIN_ROLES:
        raise ValueError("Invalid admin role.")

    admin_id = str(uuid4())
    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO admins (
                admin_id,
                full_name,
                email,
                password_hash,
                role,
                is_active,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                admin_id,
                full_name.strip(),
                email.strip().lower(),
                password_hash,
                role,
                1,
                timestamp,
                timestamp,
            ),
        )

    return admin_id


def get_admin_by_email(email: str) -> dict | None:
    """Find an admin using email."""

    if not isinstance(email, str) or not email.strip():
        return None

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT
                admin_id,
                full_name,
                email,
                password_hash,
                role,
                is_active,
                created_at,
                updated_at
            FROM admins
            WHERE email = ?
            """,
            (email.strip().lower(),),
        ).fetchone()

    return dict(row) if row else None


def get_admin_by_id(admin_id: str) -> dict | None:
    """Find an admin using admin ID."""

    if not isinstance(admin_id, str) or not admin_id.strip():
        return None

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT
                admin_id,
                full_name,
                email,
                password_hash,
                role,
                is_active,
                created_at,
                updated_at
            FROM admins
            WHERE admin_id = ?
            """,
            (admin_id.strip(),),
        ).fetchone()

    return dict(row) if row else None


# ============================================================
# ADMIN AUDIT LOGS
# ============================================================


def create_audit_log(
    admin_id: str,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
) -> str:
    """Record an admin activity."""

    if not isinstance(admin_id, str) or not admin_id.strip():
        raise ValueError("Admin ID cannot be empty.")

    if not isinstance(action, str) or not action.strip():
        raise ValueError("Audit action cannot be empty.")

    if (
        not isinstance(entity_type, str)
        or entity_type not in ALLOWED_AUDIT_ENTITY_TYPES
    ):
        raise ValueError("Invalid audit entity type.")

    if entity_id is not None and not isinstance(entity_id, str):
        raise ValueError("Entity ID must be a string or None.")

    if ip_address is not None and not isinstance(ip_address, str):
        raise ValueError("IP address must be a string or None.")

    if details is not None and not isinstance(details, dict):
        raise ValueError("Audit details must be a dictionary.")

    log_id = str(uuid4())
    timestamp = current_timestamp()

    details_json = json.dumps(
        details or {},
        ensure_ascii=False,
        sort_keys=True,
    )

    with get_db_connection() as connection:
        connection.execute(
            """
            INSERT INTO admin_audit_logs (
                log_id,
                admin_id,
                action,
                entity_type,
                entity_id,
                details_json,
                ip_address,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                log_id,
                admin_id.strip(),
                action.strip(),
                entity_type,
                entity_id,
                details_json,
                ip_address,
                timestamp,
            ),
        )

    return log_id


# ============================================================
# ADMIN MANAGEMENT DATABASE FUNCTIONS
# ============================================================


def count_active_super_admins() -> int:
    """Return the number of active super admins."""

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM admins
            WHERE role = 'super_admin'
              AND is_active = 1
            """
        ).fetchone()

    return int(row["total"])


def list_admins(
    limit: int = 50,
    offset: int = 0,
    role: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
) -> dict:
    """Return paginated admin records without password hashes."""

    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("Offset must be a non-negative integer.")

    if role is not None:
        if not isinstance(role, str) or role not in ALLOWED_ADMIN_ROLES:
            raise ValueError("Invalid admin role.")

    if is_active is not None and not isinstance(is_active, bool):
        raise ValueError("is_active must be a boolean.")

    if search is not None and not isinstance(search, str):
        raise ValueError("Search must be a string.")

    conditions = []
    parameters = []

    if role is not None:
        conditions.append("role = ?")
        parameters.append(role)

    if is_active is not None:
        conditions.append("is_active = ?")
        parameters.append(int(is_active))

    if search and search.strip():
        conditions.append("(full_name LIKE ? OR email LIKE ?)")

        search_value = f"%{search.strip()}%"

        parameters.extend([search_value, search_value])

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    with get_db_connection() as connection:
        total_row = connection.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM admins
            {where_clause}
            """,
            parameters,
        ).fetchone()

        rows = connection.execute(
            f"""
            SELECT
                admin_id,
                full_name,
                email,
                role,
                is_active,
                created_at,
                updated_at
            FROM admins
            {where_clause}
            ORDER BY created_at DESC, admin_id ASC
            LIMIT ? OFFSET ?
            """,
            (*parameters, limit, offset),
        ).fetchall()

    items = [
        {
            **dict(row),
            "is_active": bool(row["is_active"]),
        }
        for row in rows
    ]

    return {
        "items": items,
        "total": int(total_row["total"]),
        "limit": limit,
        "offset": offset,
    }


def update_admin(
    admin_id: str,
    full_name: str | None = None,
    email: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
) -> dict | None:
    """Update admin information safely.

    Protects the last active super admin.
    Returns None if the admin does not exist.
    """

    if not isinstance(admin_id, str) or not admin_id.strip():
        raise ValueError("Admin ID cannot be empty.")

    if full_name is not None:
        if not isinstance(full_name, str) or not full_name.strip():
            raise ValueError("Admin name cannot be empty.")

        if len(full_name.strip()) > 100:
            raise ValueError("Admin name is too long.")

    if email is not None:
        if not isinstance(email, str) or not email.strip():
            raise ValueError("Admin email cannot be empty.")

        email = email.strip().lower()

    if role is not None:
        if not isinstance(role, str) or role not in ALLOWED_ADMIN_ROLES:
            raise ValueError("Invalid admin role.")

    if is_active is not None and not isinstance(is_active, bool):
        raise ValueError("is_active must be a boolean.")

    updates = {}

    if full_name is not None:
        updates["full_name"] = full_name.strip()

    if email is not None:
        updates["email"] = email

    if role is not None:
        updates["role"] = role

    if is_active is not None:
        updates["is_active"] = int(is_active)

    if not updates:
        raise ValueError("No update fields provided.")

    with get_db_connection() as connection:
        # Serialize critical admin updates.
        connection.execute("BEGIN IMMEDIATE")

        existing = connection.execute(
            """
            SELECT admin_id, role, is_active
            FROM admins
            WHERE admin_id = ?
            """,
            (admin_id.strip(),),
        ).fetchone()

        if existing is None:
            return None

        loses_super_admin = (
            existing["role"] == "super_admin"
            and existing["is_active"] == 1
            and ((role is not None and role != "super_admin") or is_active is False)
        )

        if loses_super_admin:
            count_row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM admins
                WHERE role = 'super_admin'
                  AND is_active = 1
                """
            ).fetchone()

            if count_row["total"] <= 1:
                raise ValueError("Cannot modify the last active super admin.")

        # Column names are selected only from this fixed dictionary.
        columns = ", ".join(f"{column} = ?" for column in updates)

        values = list(updates.values())

        values.extend(
            [
                current_timestamp(),
                admin_id.strip(),
            ]
        )

        connection.execute(
            f"""
            UPDATE admins
            SET {columns},
                updated_at = ?
            WHERE admin_id = ?
            """,
            values,
        )

        updated = connection.execute(
            """
            SELECT
                admin_id,
                full_name,
                email,
                role,
                is_active,
                created_at,
                updated_at
            FROM admins
            WHERE admin_id = ?
            """,
            (admin_id.strip(),),
        ).fetchone()

    result = dict(updated)

    result["is_active"] = bool(result["is_active"])

    return result


def deactivate_admin(admin_id: str) -> dict | None:
    """Soft-deactivate an admin.

    Never permanently deletes an admin.
    Protects the last active super admin.
    """

    if not isinstance(admin_id, str) or not admin_id.strip():
        raise ValueError("Admin ID cannot be empty.")

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        existing = connection.execute(
            """
            SELECT admin_id, role, is_active
            FROM admins
            WHERE admin_id = ?
            """,
            (admin_id.strip(),),
        ).fetchone()

        if existing is None:
            return None

        if not existing["is_active"]:
            return {
                "admin_id": existing["admin_id"],
                "is_active": False,
            }

        if existing["role"] == "super_admin":
            count_row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM admins
                WHERE role = 'super_admin'
                  AND is_active = 1
                """
            ).fetchone()

            if count_row["total"] <= 1:
                raise ValueError("Cannot deactivate the last active super admin.")

        connection.execute(
            """
            UPDATE admins
            SET
                is_active = 0,
                updated_at = ?
            WHERE admin_id = ?
            """,
            (
                current_timestamp(),
                admin_id.strip(),
            ),
        )

        updated = connection.execute(
            """
            SELECT
                admin_id,
                full_name,
                email,
                role,
                is_active,
                created_at,
                updated_at
            FROM admins
            WHERE admin_id = ?
            """,
            (admin_id.strip(),),
        ).fetchone()

    result = dict(updated)

    result["is_active"] = bool(result["is_active"])

    return result


# ============================================================
# GET AUDIT LOGS
# ============================================================


def get_audit_logs(
    limit: int = 50,
    offset: int = 0,
    admin_id: str | None = None,
    action: str | None = None,
    entity_type: str | None = None,
) -> dict:
    """Return filtered and paginated admin audit logs."""

    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("Offset must be a non-negative integer.")

    if admin_id is not None:
        if not isinstance(admin_id, str) or not admin_id.strip():
            raise ValueError("Invalid admin ID.")

    if action is not None:
        if not isinstance(action, str) or not action.strip():
            raise ValueError("Invalid audit action.")

    if entity_type is not None:
        if (
            not isinstance(entity_type, str)
            or entity_type not in ALLOWED_AUDIT_ENTITY_TYPES
        ):
            raise ValueError("Invalid audit entity type.")

    conditions = []
    parameters = []

    if admin_id is not None:
        conditions.append("admin_id = ?")
        parameters.append(admin_id.strip())

    if action is not None:
        conditions.append("action = ?")
        parameters.append(action.strip())

    if entity_type is not None:
        conditions.append("entity_type = ?")
        parameters.append(entity_type)

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    with get_db_connection() as connection:
        total_row = connection.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM admin_audit_logs
            {where_clause}
            """,
            parameters,
        ).fetchone()

        rows = connection.execute(
            f"""
            SELECT
                log_id,
                admin_id,
                action,
                entity_type,
                entity_id,
                details_json,
                ip_address,
                created_at
            FROM admin_audit_logs
            {where_clause}
            ORDER BY created_at DESC, log_id DESC
            LIMIT ? OFFSET ?
            """,
            (*parameters, limit, offset),
        ).fetchall()

    items = []

    for row in rows:
        item = dict(row)

        try:
            details_json = item.pop("details_json")
            item["details"] = json.loads(details_json)

            if not isinstance(item["details"], dict):
                item["details"] = {}

        except (TypeError, ValueError):
            item.pop("details_json", None)
            item["details"] = {}

        items.append(item)

    return {
        "items": items,
        "total": int(total_row["total"]),
        "limit": limit,
        "offset": offset,
    }


# ============================================================
# ADMIN DASHBOARD SUMMARY
# ============================================================


def get_dashboard_summary(
    recent_limit: int = 5,
) -> dict:
    """
    Return safe, read-only statistics for the admin dashboard.

    Cancelled orders are excluded from total order value.
    Revenue is grouped by currency and stored in minor units
    (for example, paisa for BDT).
    """

    if (
        isinstance(recent_limit, bool)
        or not isinstance(recent_limit, int)
        or not 1 <= recent_limit <= 20
    ):
        raise ValueError("Recent limit must be between 1 and 20.")

    with get_db_connection() as connection:
        # ----------------------------------------------------
        # CUSTOMER STATISTICS
        # ----------------------------------------------------

        customer_row = connection.execute(
            """
            SELECT
                COUNT(*) AS total,

                COALESCE(
                    SUM(
                        CASE
                            WHEN is_active = 1 THEN 1
                            ELSE 0
                        END
                    ),
                    0
                ) AS active

            FROM customers
            """
        ).fetchone()

        # ----------------------------------------------------
        # ACTIVE ADMIN COUNT
        # ----------------------------------------------------

        admin_row = connection.execute(
            """
            SELECT COUNT(*) AS active
            FROM admins
            WHERE is_active = 1
            """
        ).fetchone()

        # ----------------------------------------------------
        # TOTAL ORDER COUNT
        # ----------------------------------------------------

        order_row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM orders
            """
        ).fetchone()

        # ----------------------------------------------------
        # ORDER STATUS BREAKDOWN
        # ----------------------------------------------------

        status_rows = connection.execute(
            """
            SELECT
                status,
                COUNT(*) AS total
            FROM orders
            GROUP BY status
            ORDER BY status ASC
            """
        ).fetchall()

        order_statuses = {row["status"]: int(row["total"]) for row in status_rows}

        # ----------------------------------------------------
        # TOTAL ORDER VALUE BY CURRENCY
        # ----------------------------------------------------

        value_rows = connection.execute(
            """
            SELECT
                currency,
                COALESCE(
                    SUM(total_amount_paisa),
                    0
                ) AS total_amount_paisa

            FROM orders

            WHERE status != 'cancelled'

            GROUP BY currency

            ORDER BY currency ASC
            """
        ).fetchall()

        total_order_value = [
            {
                "currency": row["currency"],
                "total_amount_paisa": int(row["total_amount_paisa"]),
            }
            for row in value_rows
        ]

        # ----------------------------------------------------
        # RECENT ORDERS
        # ----------------------------------------------------

        recent_order_rows = connection.execute(
            """
            SELECT
                orders.order_id,
                customers.full_name AS customer_name,
                orders.total_amount_paisa,
                orders.currency,
                orders.status,
                orders.created_at

            FROM orders

            INNER JOIN customers
                ON customers.customer_id = orders.customer_id

            ORDER BY
                orders.created_at DESC,
                orders.rowid DESC

            LIMIT ?
            """,
            (recent_limit,),
        ).fetchall()

        recent_orders = [
            {
                "order_id": row["order_id"],
                "customer_name": row["customer_name"],
                "total_amount_paisa": int(row["total_amount_paisa"]),
                "currency": row["currency"],
                "status": row["status"],
                "created_at": row["created_at"],
            }
            for row in recent_order_rows
        ]

        # ----------------------------------------------------
        # RECENT ADMIN ACTIVITIES
        # ----------------------------------------------------

        activity_rows = connection.execute(
            """
            SELECT
                admins.full_name AS admin_name,
                admin_audit_logs.action,
                admin_audit_logs.entity_type,
                admin_audit_logs.created_at

            FROM admin_audit_logs

            INNER JOIN admins
                ON admins.admin_id = admin_audit_logs.admin_id

            ORDER BY
                admin_audit_logs.created_at DESC,
                admin_audit_logs.rowid DESC

            LIMIT ?
            """,
            (recent_limit,),
        ).fetchall()

        recent_activities = [
            {
                "admin_name": row["admin_name"],
                "action": row["action"],
                "entity_type": row["entity_type"],
                "created_at": row["created_at"],
            }
            for row in activity_rows
        ]

    # --------------------------------------------------------
    # DASHBOARD RESPONSE
    # --------------------------------------------------------

    return {
        "customers": {
            "total": int(customer_row["total"]),
            "active": int(customer_row["active"]),
        },
        "admins": {
            "active": int(admin_row["active"]),
        },
        "orders": {
            "total": int(order_row["total"]),
            "by_status": order_statuses,
            "total_order_value": total_order_value,
        },
        "recent_orders": recent_orders,
        "recent_activities": recent_activities,
    }


# ============================================================
# CUSTOMER MANAGEMENT DATABASE FUNCTIONS
# ============================================================


def list_customers(
    limit: int = 50,
    offset: int = 0,
    is_active: bool | None = None,
    search: str | None = None,
) -> dict:
    """Return paginated customer records without password hashes."""

    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("Offset must be a non-negative integer.")

    if is_active is not None and not isinstance(is_active, bool):
        raise ValueError("is_active must be a boolean.")

    if search is not None and not isinstance(search, str):
        raise ValueError("Search must be a string.")

    conditions = []
    parameters = []

    if is_active is not None:
        conditions.append("is_active = ?")
        parameters.append(int(is_active))

    if search and search.strip():
        conditions.append("(full_name LIKE ? OR email LIKE ?)")

        search_value = f"%{search.strip()}%"

        parameters.extend([search_value, search_value])

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    with get_db_connection() as connection:
        total_row = connection.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM customers
            {where_clause}
            """,
            parameters,
        ).fetchone()

        rows = connection.execute(
            f"""
            SELECT
                customer_id,
                full_name,
                email,
                is_active,
                created_at,
                updated_at
            FROM customers
            {where_clause}
            ORDER BY created_at DESC, customer_id ASC
            LIMIT ? OFFSET ?
            """,
            (*parameters, limit, offset),
        ).fetchall()

    items = [
        {
            **dict(row),
            "is_active": bool(row["is_active"]),
        }
        for row in rows
    ]

    return {
        "items": items,
        "total": int(total_row["total"]),
        "limit": limit,
        "offset": offset,
    }


def get_customer_details(customer_id: str) -> dict | None:
    """Return safe customer details without password hashes."""

    if not isinstance(customer_id, str) or not customer_id.strip():
        raise ValueError("Customer ID cannot be empty.")

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT
                customer_id,
                full_name,
                email,
                is_active,
                created_at,
                updated_at
            FROM customers
            WHERE customer_id = ?
            """,
            (customer_id.strip(),),
        ).fetchone()

    if row is None:
        return None

    result = dict(row)
    result["is_active"] = bool(result["is_active"])

    return result


def update_customer_status(
    customer_id: str,
    is_active: bool,
) -> dict | None:
    """Activate or deactivate a customer account."""

    if not isinstance(customer_id, str) or not customer_id.strip():
        raise ValueError("Customer ID cannot be empty.")

    if not isinstance(is_active, bool):
        raise ValueError("is_active must be a boolean.")

    with get_db_connection() as connection:
        connection.execute(
            """
            UPDATE customers
            SET
                is_active = ?,
                updated_at = ?
            WHERE customer_id = ?
            """,
            (
                int(is_active),
                current_timestamp(),
                customer_id.strip(),
            ),
        )

        row = connection.execute(
            """
            SELECT
                customer_id,
                full_name,
                email,
                is_active,
                created_at,
                updated_at
            FROM customers
            WHERE customer_id = ?
            """,
            (customer_id.strip(),),
        ).fetchone()

    if row is None:
        return None

    result = dict(row)
    result["is_active"] = bool(result["is_active"])

    return result


def count_customers(
    is_active: bool | None = None,
) -> int:
    """Return total customer count, optionally filtered by status."""

    if is_active is not None and not isinstance(is_active, bool):
        raise ValueError("is_active must be a boolean.")

    with get_db_connection() as connection:
        if is_active is None:
            row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM customers
                """
            ).fetchone()

        else:
            row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM customers
                WHERE is_active = ?
                """,
                (int(is_active),),
            ).fetchone()

    return int(row["total"])


# ============================================================
# SUPPORT CONVERSATION MANAGEMENT
# ============================================================


def create_support_conversation(
    session_id: str,
) -> dict | None:
    """Create one support conversation for a valid chat session."""

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    session_id = session_id.strip()

    conversation_id = str(uuid4())
    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        session = connection.execute(
            """
            SELECT session_id
            FROM chat_sessions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

        if session is None:
            return None

        existing = connection.execute(
            """
            SELECT
                conversation_id,
                session_id,
                assigned_admin_id,
                status,
                priority,
                created_at,
                updated_at,
                resolved_at,
                closed_at
            FROM support_conversations
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

        if existing is not None:
            return dict(existing)

        connection.execute(
            """
            INSERT INTO support_conversations (
                conversation_id,
                session_id,
                status,
                priority,
                created_at,
                updated_at
            )
            VALUES (?, ?, 'open', 'normal', ?, ?)
            """,
            (
                conversation_id,
                session_id,
                timestamp,
                timestamp,
            ),
        )

        created = connection.execute(
            """
            SELECT
                conversation_id,
                session_id,
                assigned_admin_id,
                status,
                priority,
                created_at,
                updated_at,
                resolved_at,
                closed_at
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

    return dict(created) if created else None


def create_support_conversation_with_message(
    session_id: str,
    initial_message: str,
) -> dict | None:
    """
    Atomically create a support conversation and its initial
    customer message.

    Existing conversations are returned without inserting
    another initial message.
    """

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Session ID cannot be empty.")

    if not isinstance(initial_message, str) or not initial_message.strip():
        raise ValueError("Initial message cannot be empty.")

    session_id = session_id.strip()
    initial_message = initial_message.strip()

    conversation_id = str(uuid4())
    message_id = str(uuid4())
    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        session = connection.execute(
            """
            SELECT session_id
            FROM chat_sessions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

        if session is None:
            return None

        existing = connection.execute(
            """
            SELECT
                conversation_id,
                session_id,
                assigned_admin_id,
                status,
                priority,
                created_at,
                updated_at,
                resolved_at,
                closed_at
            FROM support_conversations
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

        if existing is not None:
            return {
                "conversation": dict(existing),
                "created": False,
            }

        connection.execute(
            """
            INSERT INTO support_conversations (
                conversation_id,
                session_id,
                status,
                priority,
                created_at,
                updated_at
            )
            VALUES (?, ?, 'open', 'normal', ?, ?)
            """,
            (
                conversation_id,
                session_id,
                timestamp,
                timestamp,
            ),
        )

        connection.execute(
            """
            INSERT INTO support_messages (
                message_id,
                conversation_id,
                sender_type,
                sender_admin_id,
                content,
                created_at
            )
            VALUES (?, ?, 'customer', NULL, ?, ?)
            """,
            (
                message_id,
                conversation_id,
                initial_message,
                timestamp,
            ),
        )

        created = connection.execute(
            """
            SELECT
                conversation_id,
                session_id,
                assigned_admin_id,
                status,
                priority,
                created_at,
                updated_at,
                resolved_at,
                closed_at
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

        saved_message = connection.execute(
            """
            SELECT
                message_id,
                conversation_id,
                sender_type,
                sender_admin_id,
                content,
                created_at
            FROM support_messages
            WHERE message_id = ?
            """,
            (message_id,),
        ).fetchone()

    return {
        "conversation": dict(created),
        "message": dict(saved_message),
        "created": True,
    }


def get_support_conversation(
    conversation_id: str,
) -> dict | None:
    """Return a support conversation by its ID, including customer details."""

    if not isinstance(conversation_id, str) or not conversation_id.strip():
        return None

    with get_db_connection() as connection:
        row = connection.execute(
            """
            SELECT
                sc.conversation_id,
                sc.session_id,
                cs.customer_id,
                c.full_name AS customer_name,
                sc.assigned_admin_id,
                sc.status,
                sc.priority,
                sc.created_at,
                sc.updated_at,
                sc.resolved_at,
                sc.closed_at
            FROM support_conversations AS sc
            LEFT JOIN chat_sessions AS cs
                ON sc.session_id = cs.session_id
            LEFT JOIN customers AS c
                ON cs.customer_id = c.customer_id
            WHERE sc.conversation_id = ?
            """,
            (conversation_id.strip(),),
        ).fetchone()

    return dict(row) if row else None


def assign_support_conversation(
    conversation_id: str,
    admin_id: str,
) -> dict | None:
    """Assign a support conversation to an active admin."""

    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ValueError("Conversation ID cannot be empty.")

    if not isinstance(admin_id, str) or not admin_id.strip():
        raise ValueError("Admin ID cannot be empty.")

    conversation_id = conversation_id.strip()
    admin_id = admin_id.strip()

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        conversation = connection.execute(
            """
            SELECT conversation_id
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

        if conversation is None:
            return None

        admin = connection.execute(
            """
            SELECT admin_id, is_active
            FROM admins
            WHERE admin_id = ?
            """,
            (admin_id,),
        ).fetchone()

        if admin is None or admin["is_active"] != 1:
            return None

        timestamp = current_timestamp()

        connection.execute(
            """
            UPDATE support_conversations
            SET
                assigned_admin_id = ?,
                updated_at = ?
            WHERE conversation_id = ?
            """,
            (
                admin_id,
                timestamp,
                conversation_id,
            ),
        )

        updated = connection.execute(
            """
            SELECT
                conversation_id,
                session_id,
                assigned_admin_id,
                status,
                priority,
                created_at,
                updated_at,
                resolved_at,
                closed_at
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

    return dict(updated) if updated else None


# ============================================================
# SUPPORT CONVERSATION STATUS AND PRIORITY
# ============================================================


def update_support_conversation_status(conversation_id: str, status: str):
    """Update support conversation status and lifecycle timestamps."""

    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ValueError("conversation_id must not be empty.")

    if not isinstance(status, str) or not status.strip():
        raise ValueError("status must not be empty.")

    conversation_id = conversation_id.strip()
    status = status.strip().lower()

    allowed_statuses = {"open", "pending", "resolved", "closed"}

    if status not in allowed_statuses:
        raise ValueError(
            "Invalid status. Allowed values: open, pending, resolved, closed."
        )

    timestamp = current_timestamp()

    resolved_at = timestamp if status == "resolved" else None
    closed_at = timestamp if status == "closed" else None

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        connection.execute(
            """
            UPDATE support_conversations
            SET
                status = ?,
                resolved_at = ?,
                closed_at = ?,
                updated_at = ?
            WHERE conversation_id = ?
            """,
            (
                status,
                resolved_at,
                closed_at,
                timestamp,
                conversation_id,
            ),
        )

        updated = connection.execute(
            """
            SELECT *
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

    return dict(updated) if updated else None


def update_support_conversation_priority(
    conversation_id: str,
    priority: str,
):
    """Update support conversation priority."""

    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ValueError("conversation_id must not be empty.")

    if not isinstance(priority, str) or not priority.strip():
        raise ValueError("priority must not be empty.")

    conversation_id = conversation_id.strip()
    priority = priority.strip().lower()

    allowed_priorities = {"low", "normal", "high", "urgent"}

    if priority not in allowed_priorities:
        raise ValueError("Invalid priority. Allowed values: low, normal, high, urgent.")

    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        connection.execute(
            """
            UPDATE support_conversations
            SET
                priority = ?,
                updated_at = ?
            WHERE conversation_id = ?
            """,
            (
                priority,
                timestamp,
                conversation_id,
            ),
        )

        updated = connection.execute(
            """
            SELECT *
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

    return dict(updated) if updated else None


# ============================================================
# SUPPORT MESSAGE OPERATIONS
# ============================================================


def save_support_message(
    conversation_id: str,
    sender_type: str,
    content: str,
    sender_admin_id: str = None,
):
    """Save a customer, admin, or system support message."""

    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ValueError("conversation_id must not be empty.")

    if not isinstance(sender_type, str) or not sender_type.strip():
        raise ValueError("sender_type must not be empty.")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Message content must not be empty.")

    conversation_id = conversation_id.strip()
    sender_type = sender_type.strip().lower()
    content = content.strip()

    allowed_sender_types = {"customer", "admin", "system"}

    if sender_type not in allowed_sender_types:
        raise ValueError(
            "Invalid sender_type. Allowed values: customer, admin, system."
        )

    if sender_type == "admin":
        if not isinstance(sender_admin_id, str) or not sender_admin_id.strip():
            raise ValueError("sender_admin_id is required for admin messages.")

        sender_admin_id = sender_admin_id.strip()

    elif sender_admin_id is not None:
        raise ValueError("sender_admin_id must only be provided for admin messages.")

    message_id = str(uuid4())
    timestamp = current_timestamp()

    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        conversation = connection.execute(
            """
            SELECT conversation_id
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

        if conversation is None:
            return None

        connection.execute(
            """
            INSERT INTO support_messages (
                message_id,
                conversation_id,
                sender_type,
                sender_admin_id,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                conversation_id,
                sender_type,
                sender_admin_id,
                content,
                timestamp,
            ),
        )

        connection.execute(
            """
            UPDATE support_conversations
            SET updated_at = ?
            WHERE conversation_id = ?
            """,
            (
                timestamp,
                conversation_id,
            ),
        )

        saved_message = connection.execute(
            """
            SELECT
                message_id,
                conversation_id,
                sender_type,
                sender_admin_id,
                content,
                created_at
            FROM support_messages
            WHERE message_id = ?
            """,
            (message_id,),
        ).fetchone()

    return dict(saved_message) if saved_message else None


def get_support_messages(
    conversation_id: str,
    limit: int = 50,
    offset: int = 0,
):
    """Retrieve support messages in chronological order."""

    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ValueError("conversation_id must not be empty.")

    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit must be an integer.")

    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100.")

    if isinstance(offset, bool) or not isinstance(offset, int):
        raise ValueError("offset must be an integer.")

    if offset < 0:
        raise ValueError("offset must not be negative.")

    conversation_id = conversation_id.strip()

    with get_db_connection() as connection:
        conversation = connection.execute(
            """
            SELECT conversation_id
            FROM support_conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

        if conversation is None:
            return []

        messages = connection.execute(
            """
            SELECT
                message_id,
                conversation_id,
                sender_type,
                sender_admin_id,
                content,
                created_at
            FROM support_messages
            WHERE conversation_id = ?
            ORDER BY created_at ASC, rowid ASC
            LIMIT ?
            OFFSET ?
            """,
            (
                conversation_id,
                limit,
                offset,
            ),
        ).fetchall()

    return [dict(message) for message in messages]


def list_support_conversations(
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """List support conversations with safe customer and admin details."""

    valid_statuses = {
        "open",
        "pending",
        "resolved",
        "closed",
    }

    # Validate status.
    if status is not None:
        if not isinstance(status, str) or not status.strip():
            raise ValueError("status must be a valid status or None.")

        status = status.strip().lower()

        if status not in valid_statuses:
            raise ValueError("Invalid support conversation status.")

    # Validate limit.
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit must be an integer.")

    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100.")

    # Validate offset.
    if isinstance(offset, bool) or not isinstance(offset, int):
        raise ValueError("offset must be an integer.")

    if offset < 0:
        raise ValueError("offset must not be negative.")

    with get_db_connection() as connection:
        conversations = connection.execute(
            """
            SELECT
                sc.conversation_id,
                sc.session_id,

                cs.customer_id,
                c.full_name AS customer_name,

                sc.assigned_admin_id,
                a.full_name AS assigned_admin_name,

                sc.status,
                sc.priority,

                sc.created_at,
                sc.updated_at,
                sc.resolved_at,
                sc.closed_at

            FROM support_conversations AS sc

            LEFT JOIN chat_sessions AS cs
                ON sc.session_id = cs.session_id

            LEFT JOIN customers AS c
                ON cs.customer_id = c.customer_id

            LEFT JOIN admins AS a
                ON sc.assigned_admin_id = a.admin_id

            WHERE (? IS NULL OR sc.status = ?)

            ORDER BY
                sc.updated_at DESC,
                sc.created_at DESC,
                sc.conversation_id ASC

            LIMIT ?
            OFFSET ?
            """,
            (
                status,
                status,
                limit,
                offset,
            ),
        ).fetchall()

    return [dict(conversation) for conversation in conversations]
