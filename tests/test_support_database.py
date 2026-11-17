import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.db import database


class TestSupportDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_support.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )
        self.db_patcher.start()

        database.init_db()

        self.session_token = "test-support-session-token-123456"
        self.session_id = database.create_session(
            session_token=self.session_token
        )

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    # ========================================================
    # BASIC CREATION
    # ========================================================

    def test_create_support_conversation_with_initial_message(self):
        result = database.create_support_conversation_with_message(
            self.session_id,
            "I need help with my order.",
        )

        self.assertIsNotNone(result)
        self.assertTrue(result["created"])

        conversation = result["conversation"]
        message = result["message"]

        self.assertEqual(conversation["session_id"], self.session_id)
        self.assertEqual(conversation["status"], "open")
        self.assertEqual(conversation["priority"], "normal")

        self.assertEqual(message["conversation_id"], conversation["conversation_id"])
        self.assertEqual(message["sender_type"], "customer")
        self.assertIsNone(message["sender_admin_id"])
        self.assertEqual(message["content"], "I need help with my order.")

    # ========================================================
    # DUPLICATE HANDOFF PROTECTION
    # ========================================================

    def test_repeated_handoff_returns_existing_conversation(self):
        first_result = database.create_support_conversation_with_message(
            self.session_id,
            "First handoff message.",
        )

        second_result = database.create_support_conversation_with_message(
            self.session_id,
            "Second handoff message.",
        )

        self.assertTrue(first_result["created"])
        self.assertFalse(second_result["created"])

        self.assertEqual(
            first_result["conversation"]["conversation_id"],
            second_result["conversation"]["conversation_id"],
        )

        self.assertNotIn("message", second_result)

    def test_repeated_handoff_does_not_duplicate_initial_message(self):
        database.create_support_conversation_with_message(
            self.session_id,
            "Initial customer message.",
        )

        database.create_support_conversation_with_message(
            self.session_id,
            "Another attempted initial message.",
        )

        with database.get_db_connection() as connection:
            conversation_count = connection.execute(
                """
                SELECT COUNT(*)
                FROM support_conversations
                WHERE session_id = ?
                """,
                (self.session_id,),
            ).fetchone()[0]

            message_count = connection.execute(
                """
                SELECT COUNT(*)
                FROM support_messages
                WHERE conversation_id = (
                    SELECT conversation_id
                    FROM support_conversations
                    WHERE session_id = ?
                )
                """,
                (self.session_id,),
            ).fetchone()[0]

        self.assertEqual(conversation_count, 1)
        self.assertEqual(message_count, 1)

    # ========================================================
    # INVALID SESSION
    # ========================================================

    def test_nonexistent_session_returns_none(self):
        result = database.create_support_conversation_with_message(
            "nonexistent-session-id",
            "Hello support.",
        )

        self.assertIsNone(result)

    # ========================================================
    # INPUT VALIDATION
    # ========================================================

    def test_empty_session_id_is_rejected(self):
        for invalid_session_id in ("", "   "):
            with self.subTest(session_id=repr(invalid_session_id)):
                with self.assertRaises(ValueError):
                    database.create_support_conversation_with_message(
                        invalid_session_id,
                        "Hello support.",
                    )

    def test_empty_initial_message_is_rejected(self):
        for invalid_message in ("", "   "):
            with self.subTest(message=repr(invalid_message)):
                with self.assertRaises(ValueError):
                    database.create_support_conversation_with_message(
                        self.session_id,
                        invalid_message,
                    )

    # ========================================================
    # ATOMIC TRANSACTION / ROLLBACK
    # ========================================================

    def test_message_insert_failure_rolls_back_conversation(self):

        with database.get_db_connection() as connection:
            connection.execute(
                """
                CREATE TRIGGER fail_support_message_insert
                BEFORE INSERT ON support_messages
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'simulated message insertion failure'
                    );
                END;
                """
            )

        with self.assertRaises(sqlite3.IntegrityError):
            database.create_support_conversation_with_message(
                self.session_id,
                "This message should fail.",
            )

        with database.get_db_connection() as connection:
            conversation_count = connection.execute(
                """
                SELECT COUNT(*)
                FROM support_conversations
                WHERE session_id = ?
                """,
                (self.session_id,),
            ).fetchone()[0]

            message_count = connection.execute(
                """
                SELECT COUNT(*)
                FROM support_messages
                """,
            ).fetchone()[0]

        self.assertEqual(
            conversation_count,
            0,
            "Conversation should be rolled back after message insertion failure.",
        )

        self.assertEqual(
            message_count,
            0,
            "No support message should remain after transaction rollback.",
        )


if __name__ == "__main__":
    unittest.main()
