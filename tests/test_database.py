import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.db import database


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )
        self.db_patcher.start()

        database.init_db()

        self.session_token = "test-secure-session-token-123456"

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def create_test_session(self):
        """Create a session with a test token."""
        return database.create_session(session_token=self.session_token)

    # ========================================================
    # SESSION TESTS
    # ========================================================

    def test_create_session(self):
        session_id = self.create_test_session()

        self.assertIsInstance(session_id, str)
        self.assertTrue(database.session_exists(session_id))

    def test_session_not_found(self):
        self.assertFalse(database.session_exists("unknown-session"))

    def test_create_session_rejects_empty_token(self):
        with self.assertRaises(ValueError):
            database.create_session("")

        with self.assertRaises(ValueError):
            database.create_session("   ")

    # ========================================================
    # SESSION TOKEN SECURITY TESTS
    # ========================================================

    def test_correct_session_token_is_verified(self):
        session_id = self.create_test_session()

        result = database.verify_session_token(
            session_id,
            self.session_token,
        )

        self.assertTrue(result)

    def test_wrong_session_token_is_rejected(self):
        session_id = self.create_test_session()

        result = database.verify_session_token(
            session_id,
            "wrong-session-token",
        )

        self.assertFalse(result)

    def test_empty_session_token_is_rejected(self):
        session_id = self.create_test_session()

        result = database.verify_session_token(
            session_id,
            "",
        )

        self.assertFalse(result)

    def test_unknown_session_token_is_rejected(self):
        result = database.verify_session_token(
            "unknown-session",
            self.session_token,
        )

        self.assertFalse(result)

    def test_token_hash_is_stored_not_plaintext(self):
        session_id = self.create_test_session()

        with database.get_db_connection() as connection:
            row = connection.execute(
                """
                SELECT token_hash
                FROM chat_sessions
                WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()

        expected_hash = hashlib.sha256(self.session_token.encode("utf-8")).hexdigest()

        self.assertEqual(row["token_hash"], expected_hash)
        self.assertNotEqual(
            row["token_hash"],
            self.session_token,
        )

    def test_legacy_session_without_token_is_rejected(self):
        """Old sessions with NULL token_hash must not be accessible."""

        session_id = "legacy-session-001"
        timestamp = database.current_timestamp()

        with database.get_db_connection() as connection:
            connection.execute(
                """
                INSERT INTO chat_sessions (
                    session_id,
                    created_at,
                    updated_at,
                    token_hash
                )
                VALUES (?, ?, ?, NULL)
                """,
                (
                    session_id,
                    timestamp,
                    timestamp,
                ),
            )

        self.assertTrue(database.session_exists(session_id))

        self.assertFalse(
            database.verify_session_token(
                session_id,
                self.session_token,
            )
        )

    # ========================================================
    # MESSAGE TESTS
    # ========================================================

    def test_save_and_retrieve_messages(self):
        session_id = self.create_test_session()

        database.save_message(
            session_id,
            "user",
            "Hello ShopBD",
        )

        database.save_message(
            session_id,
            "assistant",
            "Welcome to ShopBD",
        )

        messages = database.get_recent_messages(session_id)

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[0]["content"], "Hello ShopBD")
        self.assertEqual(messages[1]["role"], "assistant")
        self.assertEqual(messages[1]["content"], "Welcome to ShopBD")

    def test_recent_message_limit(self):
        session_id = self.create_test_session()

        for number in range(5):
            database.save_message(
                session_id,
                "user",
                f"Message {number}",
            )

        messages = database.get_recent_messages(
            session_id,
            limit=2,
        )

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["content"], "Message 3")
        self.assertEqual(messages[1]["content"], "Message 4")

    def test_invalid_role_rejected(self):
        session_id = self.create_test_session()

        with self.assertRaises(ValueError):
            database.save_message(
                session_id,
                "admin",
                "Unauthorized role",
            )

    def test_empty_message_rejected(self):
        session_id = self.create_test_session()

        with self.assertRaises(ValueError):
            database.save_message(
                session_id,
                "user",
                "   ",
            )

    def test_invalid_message_limit_rejected(self):
        session_id = self.create_test_session()

        with self.assertRaises(ValueError):
            database.get_recent_messages(
                session_id,
                limit=0,
            )

    # ========================================================
    # ATOMIC EXCHANGE TESTS
    # ========================================================

    def test_save_exchange(self):
        session_id = self.create_test_session()

        database.save_exchange(
            session_id=session_id,
            user_message="Hello ShopBD",
            assistant_message="Welcome to ShopBD",
        )

        messages = database.get_recent_messages(session_id)

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[0]["content"], "Hello ShopBD")
        self.assertEqual(messages[1]["role"], "assistant")
        self.assertEqual(messages[1]["content"], "Welcome to ShopBD")

    def test_save_exchange_rolls_back_on_failure(self):
        session_id = self.create_test_session()

        with database.get_db_connection() as connection:
            connection.execute(
                """
                CREATE TRIGGER fail_assistant_insert
                BEFORE INSERT ON chat_messages
                WHEN NEW.role = 'assistant'
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Simulated assistant insert failure'
                    );
                END;
                """
            )

        with self.assertRaises(sqlite3.IntegrityError):
            database.save_exchange(
                session_id=session_id,
                user_message="Hello",
                assistant_message="Welcome",
            )

        messages = database.get_recent_messages(session_id)

        self.assertEqual(messages, [])

    def test_save_exchange_rejects_empty_messages(self):
        session_id = self.create_test_session()

        with self.assertRaises(ValueError):
            database.save_exchange(
                session_id,
                "",
                "Assistant response",
            )

        with self.assertRaises(ValueError):
            database.save_exchange(
                session_id,
                "Customer message",
                "   ",
            )

    # ========================================================
    # ADDITIONAL DATABASE COVERAGE TESTS
    # ========================================================

    def test_init_db_migrates_legacy_sessions_table(self):
        """Old databases should receive missing session columns."""

        legacy_db_path = Path(self.temp_dir.name) / "legacy.db"

        # Create legacy database and explicitly close connection.
        legacy_connection = sqlite3.connect(legacy_db_path)

        try:
            legacy_connection.execute(
                """
                CREATE TABLE chat_sessions (
                    session_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            legacy_connection.commit()
        finally:
            legacy_connection.close()

        # Run migration against the legacy database.
        with patch.object(database, "DB_PATH", legacy_db_path):
            database.init_db()

            with database.get_db_connection() as connection:
                columns = {
                    row["name"]
                    for row in connection.execute(
                        "PRAGMA table_info(chat_sessions)"
                    ).fetchall()
                }

        self.assertIn("token_hash", columns)
        self.assertIn("customer_id", columns)

    def test_create_customer_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            database.create_customer(
                "",
                "test@example.com",
                "hash",
            )

        with self.assertRaises(ValueError):
            database.create_customer(
                "Test User",
                "",
                "hash",
            )

        with self.assertRaises(ValueError):
            database.create_customer(
                "Test User",
                "test@example.com",
                "",
            )

    def test_get_customer_by_email_rejects_invalid_email(self):
        self.assertIsNone(database.get_customer_by_email(""))
        self.assertIsNone(database.get_customer_by_email("   "))
        self.assertIsNone(database.get_customer_by_email(None))

    def test_get_customer_by_id_rejects_invalid_id(self):
        self.assertIsNone(database.get_customer_by_id(""))
        self.assertIsNone(database.get_customer_by_id("   "))
        self.assertIsNone(database.get_customer_by_id(None))

    def test_create_session_rejects_invalid_customer_id(self):
        with self.assertRaises(ValueError):
            database.create_session(
                self.session_token,
                customer_id="",
            )

        with self.assertRaises(ValueError):
            database.create_session(
                self.session_token,
                customer_id="   ",
            )

    def test_session_exists_rejects_invalid_session_id(self):
        self.assertFalse(database.session_exists(""))
        self.assertFalse(database.session_exists("   "))
        self.assertFalse(database.session_exists(None))

    def test_get_session_customer_id_for_guest_session(self):
        session_id = self.create_test_session()

        self.assertIsNone(database.get_session_customer_id(session_id))

    def test_get_session_customer_id_for_registered_customer(self):
        customer_id = database.create_customer(
            full_name="Test Customer",
            email="customer@example.com",
            password_hash="test-password-hash",
        )

        session_id = database.create_session(
            session_token=self.session_token,
            customer_id=customer_id,
        )

        self.assertEqual(
            database.get_session_customer_id(session_id),
            customer_id,
        )

    def test_get_session_customer_id_for_unknown_session(self):
        self.assertIsNone(database.get_session_customer_id("unknown-session"))

    def test_get_session_customer_id_rejects_invalid_id(self):
        self.assertIsNone(database.get_session_customer_id(""))
        self.assertIsNone(database.get_session_customer_id("   "))
        self.assertIsNone(database.get_session_customer_id(None))

    # ========================================================
    # SUPPORT CONVERSATION ASSIGNMENT TESTS
    # ========================================================

    def create_test_admin(self, email="support@example.com"):
        """Create an active test admin."""
        return database.create_admin(
            full_name="Test Support Admin",
            email=email,
            password_hash="test-password-hash",
            role="support",
        )

    def create_test_support_conversation(self):
        """Create a support conversation using a valid session."""
        session_id = self.create_test_session()

        conversation = database.create_support_conversation(session_id)

        self.assertIsNotNone(conversation)

        return conversation
        # ========================================================

    # ATOMIC SUPPORT HANDOFF CREATION TESTS
    # ========================================================

    def test_create_support_conversation_with_message(self):
        session_id = self.create_test_session()

        result = database.create_support_conversation_with_message(
            session_id,
            "I need help with my order.",
        )

        self.assertIsNotNone(result)
        self.assertTrue(result["created"])

        conversation = result["conversation"]
        message = result["message"]

        self.assertEqual(conversation["session_id"], session_id)
        self.assertEqual(conversation["status"], "open")
        self.assertEqual(conversation["priority"], "normal")

        self.assertEqual(
            message["conversation_id"],
            conversation["conversation_id"],
        )
        self.assertEqual(message["sender_type"], "customer")
        self.assertIsNone(message["sender_admin_id"])
        self.assertEqual(
            message["content"],
            "I need help with my order.",
        )

        stored_messages = database.get_support_messages(conversation["conversation_id"])

        self.assertEqual(len(stored_messages), 1)
        self.assertEqual(
            stored_messages[0]["content"],
            "I need help with my order.",
        )

    def test_create_support_conversation_with_message_rejects_unknown_session(self):
        result = database.create_support_conversation_with_message(
            "unknown-session",
            "I need help.",
        )

        self.assertIsNone(result)

    def test_create_support_conversation_with_message_rejects_empty_session_id(self):
        for session_id in ("", "   ", None):
            with self.subTest(session_id=session_id):
                with self.assertRaises(ValueError):
                    database.create_support_conversation_with_message(
                        session_id,
                        "I need help.",
                    )

    def test_create_support_conversation_with_message_rejects_empty_message(self):
        session_id = self.create_test_session()

        for message in ("", "   ", None):
            with self.subTest(message=message):
                with self.assertRaises(ValueError):
                    database.create_support_conversation_with_message(
                        session_id,
                        message,
                    )

    def test_create_support_conversation_with_message_is_idempotent(self):
        session_id = self.create_test_session()

        first_result = database.create_support_conversation_with_message(
            session_id,
            "First handoff request.",
        )

        second_result = database.create_support_conversation_with_message(
            session_id,
            "Second handoff request.",
        )

        self.assertTrue(first_result["created"])
        self.assertFalse(second_result["created"])

        self.assertEqual(
            first_result["conversation"]["conversation_id"],
            second_result["conversation"]["conversation_id"],
        )

        self.assertNotIn("message", second_result)

        messages = database.get_support_messages(
            first_result["conversation"]["conversation_id"]
        )

        self.assertEqual(len(messages), 1)
        self.assertEqual(
            messages[0]["content"],
            "First handoff request.",
        )

    def test_create_support_conversation(self):
        conversation = self.create_test_support_conversation()

        self.assertEqual(
            conversation["session_id"],
            database.get_support_conversation(conversation["conversation_id"])[
                "session_id"
            ],
        )

        self.assertEqual(conversation["status"], "open")
        self.assertEqual(conversation["priority"], "normal")
        self.assertIsNone(conversation["assigned_admin_id"])

    def test_create_support_conversation_rejects_unknown_session(self):
        result = database.create_support_conversation("unknown-session")

        self.assertIsNone(result)

    def test_create_support_conversation_rejects_empty_session_id(self):
        with self.assertRaises(ValueError):
            database.create_support_conversation("")

        with self.assertRaises(ValueError):
            database.create_support_conversation("   ")

    def test_assign_support_conversation_to_active_admin(self):
        conversation = self.create_test_support_conversation()
        admin_id = self.create_test_admin()

        result = database.assign_support_conversation(
            conversation["conversation_id"],
            admin_id,
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["assigned_admin_id"], admin_id)

    def test_assign_support_conversation_to_unknown_admin(self):
        conversation = self.create_test_support_conversation()

        result = database.assign_support_conversation(
            conversation["conversation_id"],
            "unknown-admin-id",
        )

        self.assertIsNone(result)

        stored = database.get_support_conversation(conversation["conversation_id"])

        self.assertIsNone(stored["assigned_admin_id"])

    def test_assign_support_conversation_to_inactive_admin(self):
        conversation = self.create_test_support_conversation()
        admin_id = self.create_test_admin()

        database.deactivate_admin(admin_id)

        result = database.assign_support_conversation(
            conversation["conversation_id"],
            admin_id,
        )

        self.assertIsNone(result)

    def test_assign_unknown_support_conversation(self):
        admin_id = self.create_test_admin()

        result = database.assign_support_conversation(
            "unknown-conversation-id",
            admin_id,
        )

        self.assertIsNone(result)

    def test_assign_support_conversation_rejects_empty_ids(self):
        with self.assertRaises(ValueError):
            database.assign_support_conversation(
                "",
                "admin-id",
            )

        with self.assertRaises(ValueError):
            database.assign_support_conversation(
                "conversation-id",
                "",
            )

        with self.assertRaises(ValueError):
            database.assign_support_conversation(
                "   ",
                "admin-id",
            )

        with self.assertRaises(ValueError):
            database.assign_support_conversation(
                "conversation-id",
                "   ",
            )

    def test_assign_support_conversation_allows_reassignment(self):
        conversation = self.create_test_support_conversation()

        first_admin = self.create_test_admin("first@example.com")

        second_admin = self.create_test_admin("second@example.com")

        first_result = database.assign_support_conversation(
            conversation["conversation_id"],
            first_admin,
        )

        second_result = database.assign_support_conversation(
            conversation["conversation_id"],
            second_admin,
        )

        self.assertEqual(
            first_result["assigned_admin_id"],
            first_admin,
        )

        self.assertEqual(
            second_result["assigned_admin_id"],
            second_admin,
        )

    def test_get_support_conversation_rejects_invalid_id(self):
        self.assertIsNone(database.get_support_conversation(""))
        self.assertIsNone(database.get_support_conversation("   "))
        self.assertIsNone(database.get_support_conversation(None))

    # ========================================================
    # SUPPORT CONVERSATION STATUS TESTS
    # ========================================================

    def test_update_support_conversation_status_to_resolved(self):
        conversation = self.create_test_support_conversation()

        result = database.update_support_conversation_status(
            conversation["conversation_id"],
            "resolved",
        )

        self.assertEqual(result["status"], "resolved")
        self.assertIsNotNone(result["resolved_at"])
        self.assertIsNone(result["closed_at"])

    def test_update_support_conversation_status_to_closed(self):
        conversation = self.create_test_support_conversation()

        result = database.update_support_conversation_status(
            conversation["conversation_id"],
            "closed",
        )

        self.assertEqual(result["status"], "closed")
        self.assertIsNone(result["resolved_at"])
        self.assertIsNotNone(result["closed_at"])

    def test_update_support_status_resets_timestamps_when_reopened(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        database.update_support_conversation_status(
            conversation_id,
            "resolved",
        )

        result = database.update_support_conversation_status(
            conversation_id,
            "open",
        )

        self.assertEqual(result["status"], "open")
        self.assertIsNone(result["resolved_at"])
        self.assertIsNone(result["closed_at"])

    def test_update_support_status_resets_old_timestamp_when_closed(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        database.update_support_conversation_status(
            conversation_id,
            "resolved",
        )

        result = database.update_support_conversation_status(
            conversation_id,
            "closed",
        )

        self.assertEqual(result["status"], "closed")
        self.assertIsNone(result["resolved_at"])
        self.assertIsNotNone(result["closed_at"])

    def test_update_support_status_to_pending_resets_timestamps(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        database.update_support_conversation_status(
            conversation_id,
            "closed",
        )

        result = database.update_support_conversation_status(
            conversation_id,
            "pending",
        )

        self.assertEqual(result["status"], "pending")
        self.assertIsNone(result["resolved_at"])
        self.assertIsNone(result["closed_at"])

    def test_update_support_status_rejects_invalid_status(self):
        conversation = self.create_test_support_conversation()

        with self.assertRaises(ValueError):
            database.update_support_conversation_status(
                conversation["conversation_id"],
                "invalid",
            )

    def test_update_support_status_rejects_empty_ids(self):
        with self.assertRaises(ValueError):
            database.update_support_conversation_status("", "open")

        with self.assertRaises(ValueError):
            database.update_support_conversation_status("   ", "open")

    def test_update_support_status_rejects_empty_status(self):
        conversation = self.create_test_support_conversation()

        with self.assertRaises(ValueError):
            database.update_support_conversation_status(
                conversation["conversation_id"],
                "",
            )

    def test_update_unknown_support_status_returns_none(self):
        result = database.update_support_conversation_status(
            "unknown-conversation-id",
            "resolved",
        )

        self.assertIsNone(result)

    # ========================================================
    # SUPPORT CONVERSATION PRIORITY TESTS
    # ========================================================

    def test_update_support_conversation_priority(self):
        conversation = self.create_test_support_conversation()

        result = database.update_support_conversation_priority(
            conversation["conversation_id"],
            "urgent",
        )

        self.assertEqual(result["priority"], "urgent")

    def test_update_support_priority_accepts_all_valid_values(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        for priority in ("low", "normal", "high", "urgent"):
            result = database.update_support_conversation_priority(
                conversation_id,
                priority,
            )

            self.assertEqual(result["priority"], priority)

    def test_update_support_priority_rejects_invalid_value(self):
        conversation = self.create_test_support_conversation()

        with self.assertRaises(ValueError):
            database.update_support_conversation_priority(
                conversation["conversation_id"],
                "critical",
            )

    def test_update_support_priority_rejects_empty_values(self):
        with self.assertRaises(ValueError):
            database.update_support_conversation_priority("", "high")

        with self.assertRaises(ValueError):
            database.update_support_conversation_priority(
                "conversation-id",
                "",
            )

    def test_update_unknown_support_priority_returns_none(self):
        result = database.update_support_conversation_priority(
            "unknown-conversation-id",
            "high",
        )

        self.assertIsNone(result)

    # ========================================================
    # SUPPORT MESSAGE SAVE TESTS
    # ========================================================

    def test_save_customer_support_message(self):
        conversation = self.create_test_support_conversation()

        result = database.save_support_message(
            conversation["conversation_id"],
            "customer",
            "I need help with my order.",
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["sender_type"], "customer")
        self.assertIsNone(result["sender_admin_id"])
        self.assertEqual(result["content"], "I need help with my order.")

    def test_save_admin_support_message(self):
        conversation = self.create_test_support_conversation()
        admin_id = self.create_test_admin()

        result = database.save_support_message(
            conversation["conversation_id"],
            "admin",
            "How can I help you?",
            sender_admin_id=admin_id,
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["sender_type"], "admin")
        self.assertEqual(result["sender_admin_id"], admin_id)

    def test_save_system_support_message(self):
        conversation = self.create_test_support_conversation()

        result = database.save_support_message(
            conversation["conversation_id"],
            "system",
            "Support conversation started.",
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["sender_type"], "system")
        self.assertIsNone(result["sender_admin_id"])

    def test_save_support_message_rejects_empty_content(self):
        conversation = self.create_test_support_conversation()

        with self.assertRaises(ValueError):
            database.save_support_message(
                conversation["conversation_id"],
                "customer",
                "",
            )

        with self.assertRaises(ValueError):
            database.save_support_message(
                conversation["conversation_id"],
                "customer",
                "   ",
            )

    def test_save_support_message_rejects_invalid_sender_type(self):
        conversation = self.create_test_support_conversation()

        with self.assertRaises(ValueError):
            database.save_support_message(
                conversation["conversation_id"],
                "guest",
                "Hello",
            )

    def test_save_admin_message_requires_admin_id(self):
        conversation = self.create_test_support_conversation()

        with self.assertRaises(ValueError):
            database.save_support_message(
                conversation["conversation_id"],
                "admin",
                "Hello",
            )

    def test_save_non_admin_message_rejects_admin_id(self):
        conversation = self.create_test_support_conversation()
        admin_id = self.create_test_admin()

        with self.assertRaises(ValueError):
            database.save_support_message(
                conversation["conversation_id"],
                "customer",
                "Hello",
                sender_admin_id=admin_id,
            )

    def test_save_admin_message_rejects_unknown_admin_id(self):
        conversation = self.create_test_support_conversation()

        with self.assertRaises(sqlite3.IntegrityError):
            database.save_support_message(
                conversation["conversation_id"],
                "admin",
                "Hello",
                sender_admin_id="unknown-admin-id",
            )

    def test_save_support_message_to_unknown_conversation(self):
        result = database.save_support_message(
            "unknown-conversation-id",
            "customer",
            "Hello",
        )

        self.assertIsNone(result)

    def test_save_support_message_rejects_empty_conversation_id(self):
        with self.assertRaises(ValueError):
            database.save_support_message(
                "",
                "customer",
                "Hello",
            )

    def test_save_support_message_updates_conversation_timestamp(self):
        conversation = self.create_test_support_conversation()

        result = database.save_support_message(
            conversation["conversation_id"],
            "customer",
            "Hello",
        )

        stored = database.get_support_conversation(conversation["conversation_id"])

        self.assertEqual(
            stored["updated_at"],
            result["created_at"],
        )

    def test_save_message_to_closed_conversation_is_allowed(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        database.update_support_conversation_status(
            conversation_id,
            "closed",
        )

        result = database.save_support_message(
            conversation_id,
            "customer",
            "I have another question.",
        )

        self.assertIsNotNone(result)

    # ========================================================
    # SUPPORT MESSAGE RETRIEVAL TESTS
    # ========================================================

    def test_get_support_messages(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        database.save_support_message(
            conversation_id,
            "customer",
            "First message",
        )

        database.save_support_message(
            conversation_id,
            "system",
            "Second message",
        )

        messages = database.get_support_messages(conversation_id)

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["content"], "First message")
        self.assertEqual(messages[1]["content"], "Second message")

    def test_get_support_messages_with_pagination(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        for number in range(5):
            database.save_support_message(
                conversation_id,
                "customer",
                f"Message {number}",
            )

        first_page = database.get_support_messages(
            conversation_id,
            limit=2,
            offset=0,
        )

        second_page = database.get_support_messages(
            conversation_id,
            limit=2,
            offset=2,
        )

        self.assertEqual(len(first_page), 2)
        self.assertEqual(len(second_page), 2)

        self.assertEqual(first_page[0]["content"], "Message 0")
        self.assertEqual(second_page[0]["content"], "Message 2")

    def test_get_support_messages_rejects_invalid_limit(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        for limit in (0, -1, 101, True, "10"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                database.get_support_messages(
                    conversation_id,
                    limit=limit,
                )

    def test_get_support_messages_rejects_invalid_offset(self):
        conversation = self.create_test_support_conversation()
        conversation_id = conversation["conversation_id"]

        for offset in (-1, True, "5"):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                database.get_support_messages(
                    conversation_id,
                    offset=offset,
                )

    def test_get_support_messages_rejects_empty_conversation_id(self):
        with self.assertRaises(ValueError):
            database.get_support_messages("")

    def test_get_support_messages_for_unknown_conversation(self):
        result = database.get_support_messages("unknown-conversation-id")

        self.assertEqual(result, [])

    # ========================================================
    # SUPPORT CONVERSATION LISTING TESTS
    # ========================================================

    def test_list_support_conversations(self):
        first = self.create_test_support_conversation()
        second = self.create_test_support_conversation()

        conversations = database.list_support_conversations()

        conversation_ids = {item["conversation_id"] for item in conversations}

        self.assertIn(first["conversation_id"], conversation_ids)
        self.assertIn(second["conversation_id"], conversation_ids)

    def test_list_support_conversations_includes_guest_details(self):
        conversation = self.create_test_support_conversation()

        results = database.list_support_conversations()

        result = next(
            item
            for item in results
            if item["conversation_id"] == conversation["conversation_id"]
        )

        self.assertIsNone(result["customer_id"])
        self.assertIsNone(result["customer_name"])
        self.assertIsNone(result["assigned_admin_id"])
        self.assertIsNone(result["assigned_admin_name"])

    def test_list_support_conversations_includes_registered_customer_name(self):
        customer_id = database.create_customer(
            full_name="Registered Test Customer",
            email="registered-test@example.com",
            password_hash="test-customer-password-hash",
        )

        session_id = database.create_session(
            "registered-customer-test-token",
            customer_id=customer_id,
        )

        conversation = database.create_support_conversation(session_id)

        results = database.list_support_conversations()

        result = next(
            item
            for item in results
            if item["conversation_id"] == conversation["conversation_id"]
        )

        self.assertEqual(result["customer_id"], customer_id)
        self.assertEqual(
            result["customer_name"],
            "Registered Test Customer",
        )

    def test_list_support_conversations_includes_assigned_admin_name(self):
        conversation = self.create_test_support_conversation()
        admin_id = self.create_test_admin()

        database.assign_support_conversation(
            conversation["conversation_id"],
            admin_id,
        )

        results = database.list_support_conversations()

        result = next(
            item
            for item in results
            if item["conversation_id"] == conversation["conversation_id"]
        )

        self.assertEqual(result["assigned_admin_id"], admin_id)
        self.assertEqual(
            result["assigned_admin_name"],
            "Test Support Admin",
        )

    def test_list_support_conversations_filters_by_status(self):
        conversation = self.create_test_support_conversation()

        open_results = database.list_support_conversations(status="open")
        pending_results = database.list_support_conversations(status="pending")

        open_ids = {item["conversation_id"] for item in open_results}

        pending_ids = {item["conversation_id"] for item in pending_results}

        self.assertIn(conversation["conversation_id"], open_ids)
        self.assertNotIn(conversation["conversation_id"], pending_ids)

    def test_list_support_conversations_normalizes_status(self):
        conversation = self.create_test_support_conversation()

        results = database.list_support_conversations(status=" OPEN ")

        conversation_ids = {item["conversation_id"] for item in results}

        self.assertIn(conversation["conversation_id"], conversation_ids)

    def test_list_support_conversations_with_pagination(self):
        for _ in range(4):
            self.create_test_support_conversation()

        all_results = database.list_support_conversations(limit=100)

        first_page = database.list_support_conversations(
            limit=2,
            offset=0,
        )

        second_page = database.list_support_conversations(
            limit=2,
            offset=2,
        )

        self.assertEqual(len(all_results), 4)
        self.assertEqual(len(first_page), 2)
        self.assertEqual(len(second_page), 2)

        first_ids = {item["conversation_id"] for item in first_page}

        second_ids = {item["conversation_id"] for item in second_page}

        self.assertTrue(first_ids.isdisjoint(second_ids))

    def test_list_support_conversations_rejects_invalid_status(self):
        for status in ("", "   ", "invalid", 123, True):
            with self.subTest(status=status), self.assertRaises(ValueError):
                database.list_support_conversations(status=status)

    def test_list_support_conversations_rejects_invalid_limit(self):
        for limit in (0, -1, 101, True, "10"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                database.list_support_conversations(limit=limit)

    def test_list_support_conversations_rejects_invalid_offset(self):
        for offset in (-1, True, "5"):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                database.list_support_conversations(offset=offset)

    def test_list_support_conversations_excludes_sensitive_fields(self):
        conversation = self.create_test_support_conversation()
        admin_id = self.create_test_admin()

        database.assign_support_conversation(
            conversation["conversation_id"],
            admin_id,
        )

        results = database.list_support_conversations()

        result = next(
            item
            for item in results
            if item["conversation_id"] == conversation["conversation_id"]
        )

        forbidden_fields = {
            "email",
            "password_hash",
            "customer_email",
            "admin_email",
            "token_hash",
            "session_token",
        }

        self.assertTrue(forbidden_fields.isdisjoint(result.keys()))


if __name__ == "__main__":
    unittest.main()
