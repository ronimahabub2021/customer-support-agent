import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.db import database


class TestAdminDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "admin_test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )
        self.db_patcher.start()

        database.init_db()

        self.admin_id = database.create_admin(
            full_name="Test Admin",
            email="admin@shopbd.com",
            password_hash="secure-test-password-hash",
            role="super_admin",
        )

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    # ========================================================
    # ADMIN CREATION TESTS
    # ========================================================

    def test_create_admin(self):
        admin_id = database.create_admin(
            "Second Admin",
            "second@shopbd.com",
            "secure-hash",
        )

        self.assertIsInstance(admin_id, str)
        self.assertTrue(admin_id)

    def test_create_admin_normalizes_email(self):
        admin_id = database.create_admin(
            "Email Admin",
            "  ADMIN2@SHOPBD.COM  ",
            "secure-hash",
        )

        admin = database.get_admin_by_email(
            "admin2@shopbd.com"
        )

        self.assertEqual(admin["admin_id"], admin_id)
        self.assertEqual(admin["email"], "admin2@shopbd.com")

    def test_create_admin_normalizes_name(self):
        admin_id = database.create_admin(
            "  Test Name  ",
            "name@shopbd.com",
            "secure-hash",
        )

        admin = database.get_admin_by_email(
            "name@shopbd.com"
        )

        self.assertEqual(admin["admin_id"], admin_id)
        self.assertEqual(admin["full_name"], "Test Name")

    def test_create_admin_rejects_empty_name(self):
        with self.assertRaises(ValueError):
            database.create_admin(
                "",
                "test@shopbd.com",
                "secure-hash",
            )

        with self.assertRaises(ValueError):
            database.create_admin(
                "   ",
                "test@shopbd.com",
                "secure-hash",
            )

    def test_create_admin_rejects_empty_email(self):
        with self.assertRaises(ValueError):
            database.create_admin(
                "Test Admin",
                "",
                "secure-hash",
            )

        with self.assertRaises(ValueError):
            database.create_admin(
                "Test Admin",
                "   ",
                "secure-hash",
            )

    def test_create_admin_rejects_empty_password_hash(self):
        with self.assertRaises(ValueError):
            database.create_admin(
                "Test Admin",
                "test@shopbd.com",
                "",
            )

        with self.assertRaises(ValueError):
            database.create_admin(
                "Test Admin",
                "test@shopbd.com",
                "   ",
            )

    def test_create_admin_rejects_invalid_role(self):
        with self.assertRaises(ValueError):
            database.create_admin(
                "Test Admin",
                "invalid@shopbd.com",
                "secure-hash",
                role="owner",
            )

        with self.assertRaises(ValueError):
            database.create_admin(
                "Test Admin",
                "invalid2@shopbd.com",
                "secure-hash",
                role=None,
            )

    def test_create_admin_accepts_all_allowed_roles(self):
        roles = [
            "super_admin",
            "admin",
            "support",
        ]

        for index, role in enumerate(roles):
            admin_id = database.create_admin(
                f"Admin {index}",
                f"role{index}@shopbd.com",
                "secure-hash",
                role=role,
            )

            admin = database.get_admin_by_email(
                f"role{index}@shopbd.com"
            )

            self.assertEqual(admin["admin_id"], admin_id)
            self.assertEqual(admin["role"], role)

    def test_duplicate_admin_email_is_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            database.create_admin(
                "Duplicate Admin",
                "ADMIN@SHOPBD.COM",
                "another-secure-hash",
            )

    def test_admin_password_hash_is_stored(self):
        admin = database.get_admin_by_email(
            "admin@shopbd.com"
        )

        self.assertEqual(
            admin["password_hash"],
            "secure-test-password-hash",
        )

    # ========================================================
    # ADMIN LOOKUP TESTS
    # ========================================================

    def test_get_admin_by_email(self):
        admin = database.get_admin_by_email(
            "admin@shopbd.com"
        )

        self.assertIsNotNone(admin)
        self.assertEqual(admin["admin_id"], self.admin_id)
        self.assertEqual(admin["full_name"], "Test Admin")
        self.assertEqual(admin["role"], "super_admin")
        self.assertEqual(admin["is_active"], 1)

    def test_get_admin_by_email_is_case_insensitive(self):
        admin = database.get_admin_by_email(
            "ADMIN@SHOPBD.COM"
        )

        self.assertIsNotNone(admin)
        self.assertEqual(admin["admin_id"], self.admin_id)

    def test_get_admin_by_email_rejects_empty_input(self):
        self.assertIsNone(database.get_admin_by_email(""))
        self.assertIsNone(database.get_admin_by_email("   "))
        self.assertIsNone(database.get_admin_by_email(None))

    def test_get_admin_by_email_returns_none_for_unknown_email(self):
        admin = database.get_admin_by_email(
            "unknown@shopbd.com"
        )

        self.assertIsNone(admin)

    # ========================================================
    # AUDIT LOG CREATION TESTS
    # ========================================================

    def test_create_audit_log(self):
        log_id = database.create_audit_log(
            admin_id=self.admin_id,
            action="admin_created",
            entity_type="admin",
            entity_id=self.admin_id,
            details={"source": "unit_test"},
            ip_address="127.0.0.1",
        )

        self.assertIsInstance(log_id, str)
        self.assertTrue(log_id)

    def test_audit_log_is_stored_correctly(self):
        log_id = database.create_audit_log(
            admin_id=self.admin_id,
            action="customer_updated",
            entity_type="customer",
            entity_id="customer-123",
            details={
                "field": "email",
                "source": "admin_dashboard",
            },
            ip_address="127.0.0.1",
        )

        with database.get_db_connection() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM admin_audit_logs
                WHERE log_id = ?
                """,
                (log_id,),
            ).fetchone()

        self.assertIsNotNone(row)
        self.assertEqual(row["admin_id"], self.admin_id)
        self.assertEqual(row["action"], "customer_updated")
        self.assertEqual(row["entity_type"], "customer")
        self.assertEqual(row["entity_id"], "customer-123")
        self.assertEqual(row["ip_address"], "127.0.0.1")

        details = json.loads(row["details_json"])

        self.assertEqual(details["field"], "email")
        self.assertEqual(details["source"], "admin_dashboard")

    def test_audit_log_supports_unicode_json(self):
        log_id = database.create_audit_log(
            admin_id=self.admin_id,
            action="customer_updated",
            entity_type="customer",
            details={
                "message": "গ্রাহকের তথ্য আপডেট হয়েছে",
            },
        )

        with database.get_db_connection() as connection:
            row = connection.execute(
                """
                SELECT details_json
                FROM admin_audit_logs
                WHERE log_id = ?
                """,
                (log_id,),
            ).fetchone()

        details = json.loads(row["details_json"])

        self.assertEqual(
            details["message"],
            "গ্রাহকের তথ্য আপডেট হয়েছে",
        )

    def test_audit_log_defaults_to_empty_details(self):
        log_id = database.create_audit_log(
            admin_id=self.admin_id,
            action="admin_login",
            entity_type="admin",
        )

        with database.get_db_connection() as connection:
            row = connection.execute(
                """
                SELECT details_json
                FROM admin_audit_logs
                WHERE log_id = ?
                """,
                (log_id,),
            ).fetchone()

        self.assertEqual(
            json.loads(row["details_json"]),
            {},
        )

    def test_audit_log_rejects_empty_admin_id(self):
        with self.assertRaises(ValueError):
            database.create_audit_log(
                "",
                "admin_login",
                "admin",
            )

    def test_audit_log_rejects_empty_action(self):
        with self.assertRaises(ValueError):
            database.create_audit_log(
                self.admin_id,
                "",
                "admin",
            )

    def test_audit_log_rejects_invalid_entity_type(self):
        with self.assertRaises(ValueError):
            database.create_audit_log(
                self.admin_id,
                "admin_login",
                "invalid_entity",
            )

    def test_audit_log_accepts_all_allowed_entity_types(self):
        entity_types = [
            "admin",
            "customer",
            "order",
            "chat",
            "system",
        ]

        for entity_type in entity_types:
            log_id = database.create_audit_log(
                admin_id=self.admin_id,
                action="test_action",
                entity_type=entity_type,
            )

            self.assertTrue(log_id)

    def test_audit_log_rejects_invalid_details(self):
        with self.assertRaises(ValueError):
            database.create_audit_log(
                self.admin_id,
                "admin_login",
                "admin",
                details="not-a-dictionary",
            )

    def test_audit_log_rejects_invalid_entity_id(self):
        with self.assertRaises(ValueError):
            database.create_audit_log(
                self.admin_id,
                "admin_login",
                "admin",
                entity_id=123,
            )

    def test_audit_log_rejects_invalid_ip_address(self):
        with self.assertRaises(ValueError):
            database.create_audit_log(
                self.admin_id,
                "admin_login",
                "admin",
                ip_address=123,
            )

    def test_audit_log_rejects_unknown_admin_id(self):
        with self.assertRaises(sqlite3.IntegrityError):
            database.create_audit_log(
                admin_id="unknown-admin-id",
                action="admin_login",
                entity_type="admin",
            )


if __name__ == "__main__":
    unittest.main()
