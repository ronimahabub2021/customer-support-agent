import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.db import database
from main import app


class TestAdminManagementAPI(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "admin_management_test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )

        self.jwt_patcher = patch.object(
            settings,
            "JWT_SECRET_KEY",
            SecretStr("admin-management-test-secret-123456"),
        )

        self.db_patcher.start()
        self.jwt_patcher.start()

        database.init_db()

        self.client = TestClient(app)
        self.client.__enter__()

        self.super_email = "super@shopbd.com"
        self.super_password = "StrongSuperPass123!"

        self.admin_email = "admin@shopbd.com"
        self.admin_password = "StrongAdminPass123!"

        self.support_email = "support@shopbd.com"
        self.support_password = "StrongSupportPass123!"

        self.super_admin_id = database.create_admin(
            full_name="Super Admin",
            email=self.super_email,
            password_hash=hash_password(self.super_password),
            role="super_admin",
        )

        self.admin_id = database.create_admin(
            full_name="Normal Admin",
            email=self.admin_email,
            password_hash=hash_password(self.admin_password),
            role="admin",
        )

        self.support_id = database.create_admin(
            full_name="Support User",
            email=self.support_email,
            password_hash=hash_password(self.support_password),
            role="support",
        )

    def tearDown(self):
        self.client.__exit__(None, None, None)

        self.jwt_patcher.stop()
        self.db_patcher.stop()

        self.temp_dir.cleanup()

    # ========================================================
    # HELPERS
    # ========================================================

    def login_admin(self, email, password):
        response = self.client.post(
            "/admin/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        return response.json()["access_token"]

    def auth_headers(self, email, password):
        token = self.login_admin(email, password)

        return {
            "Authorization": f"Bearer {token}",
        }

    def super_headers(self):
        return self.auth_headers(
            self.super_email,
            self.super_password,
        )

    def admin_headers(self):
        return self.auth_headers(
            self.admin_email,
            self.admin_password,
        )

    def support_headers(self):
        return self.auth_headers(
            self.support_email,
            self.support_password,
        )

    def create_admin_payload(self, email="newadmin@shopbd.com"):
        return {
            "full_name": "New Admin",
            "email": email,
            "password": "StrongNewAdmin123!",
            "role": "support",
        }

    # ========================================================
    # CREATE ADMIN TESTS
    # ========================================================

    def test_super_admin_can_create_admin(self):
        response = self.client.post(
            "/admin/management",
            headers=self.super_headers(),
            json=self.create_admin_payload(),
        )

        self.assertEqual(response.status_code, 201, response.text)

        data = response.json()

        self.assertEqual(data["email"], "newadmin@shopbd.com")
        self.assertEqual(data["role"], "support")
        self.assertTrue(data["is_active"])
        self.assertNotIn("password_hash", data)

        created = database.get_admin_by_email("newadmin@shopbd.com")

        self.assertIsNotNone(created)
        self.assertTrue(
            verify_password(
                "StrongNewAdmin123!",
                created["password_hash"],
            )
        )

        logs = database.get_audit_logs(
            action="admin_created",
        )

        self.assertGreaterEqual(logs["total"], 1)

    def test_normal_admin_cannot_create_admin(self):
        response = self.client.post(
            "/admin/management",
            headers=self.admin_headers(),
            json=self.create_admin_payload(),
        )

        self.assertEqual(response.status_code, 403)

    def test_support_cannot_create_admin(self):
        response = self.client.post(
            "/admin/management",
            headers=self.support_headers(),
            json=self.create_admin_payload(),
        )

        self.assertEqual(response.status_code, 403)

    def test_duplicate_admin_email_returns_409(self):
        response = self.client.post(
            "/admin/management",
            headers=self.super_headers(),
            json=self.create_admin_payload(
                email=self.admin_email,
            ),
        )

        self.assertEqual(response.status_code, 409)

    def test_create_admin_rejects_missing_token(self):
        response = self.client.post(
            "/admin/management",
            json=self.create_admin_payload(),
        )

        self.assertEqual(response.status_code, 401)

    # ========================================================
    # LIST ADMIN TESTS
    # ========================================================

    def test_super_admin_can_list_admins(self):
        response = self.client.get(
            "/admin/management",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertGreaterEqual(data["total"], 3)
        self.assertGreaterEqual(len(data["items"]), 3)

    def test_normal_admin_can_list_admins(self):
        response = self.client.get(
            "/admin/management",
            headers=self.admin_headers(),
        )

        self.assertEqual(response.status_code, 200)

    def test_support_cannot_list_admins(self):
        response = self.client.get(
            "/admin/management",
            headers=self.support_headers(),
        )

        self.assertEqual(response.status_code, 403)

    def test_admin_list_never_exposes_password_hash(self):
        response = self.client.get(
            "/admin/management",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        for admin in response.json()["items"]:
            self.assertNotIn("password_hash", admin)

    def test_admin_list_supports_role_filter(self):
        response = self.client.get(
            "/admin/management",
            params={"role": "support"},
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        for admin in response.json()["items"]:
            self.assertEqual(admin["role"], "support")

    # ========================================================
    # UPDATE ADMIN TESTS
    # ========================================================

    def test_super_admin_can_update_admin(self):
        response = self.client.patch(
            f"/admin/management/{self.admin_id}",
            headers=self.super_headers(),
            json={
                "full_name": "Updated Admin Name",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)

        data = response.json()

        self.assertEqual(
            data["full_name"],
            "Updated Admin Name",
        )

        self.assertNotIn("password_hash", data)

    def test_normal_admin_cannot_update_admin(self):
        response = self.client.patch(
            f"/admin/management/{self.support_id}",
            headers=self.admin_headers(),
            json={
                "full_name": "Unauthorized Update",
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_update_admin_duplicate_email_returns_409(self):
        response = self.client.patch(
            f"/admin/management/{self.admin_id}",
            headers=self.super_headers(),
            json={
                "email": self.support_email,
            },
        )

        self.assertEqual(response.status_code, 409)

    def test_update_admin_cannot_deactivate_self(self):
        response = self.client.patch(
            f"/admin/management/{self.super_admin_id}",
            headers=self.super_headers(),
            json={
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 403)

        admin = database.get_admin_by_id(
            self.super_admin_id,
        )

        self.assertTrue(admin["is_active"])

    def test_update_admin_nonexistent_id_returns_404(self):
        response = self.client.patch(
            "/admin/management/nonexistent-admin-id",
            headers=self.super_headers(),
            json={
                "full_name": "Updated Name",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_update_admin_empty_payload_returns_400(self):
        response = self.client.patch(
            f"/admin/management/{self.admin_id}",
            headers=self.super_headers(),
            json={},
        )

        self.assertEqual(response.status_code, 400)

    def test_last_super_admin_cannot_be_demoted(self):
        response = self.client.patch(
            f"/admin/management/{self.super_admin_id}",
            headers=self.super_headers(),
            json={
                "role": "admin",
            },
        )

        self.assertEqual(response.status_code, 409)

        admin = database.get_admin_by_id(
            self.super_admin_id,
        )

        self.assertEqual(admin["role"], "super_admin")

    # ========================================================
    # DEACTIVATE ADMIN TESTS
    # ========================================================

    def test_super_admin_can_deactivate_admin(self):
        response = self.client.delete(
            f"/admin/management/{self.admin_id}",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200, response.text)

        self.assertFalse(response.json()["is_active"])
        self.assertNotIn("password_hash", response.json())

    def test_normal_admin_cannot_deactivate_admin(self):
        response = self.client.delete(
            f"/admin/management/{self.support_id}",
            headers=self.admin_headers(),
        )

        self.assertEqual(response.status_code, 403)

    def test_super_admin_cannot_deactivate_self(self):
        response = self.client.delete(
            f"/admin/management/{self.super_admin_id}",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 403)

    def test_deactivate_nonexistent_admin_returns_404(self):
        response = self.client.delete(
            "/admin/management/nonexistent-admin-id",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 404)

    # ========================================================
    # AUDIT LOG TESTS
    # ========================================================
    def test_unauthenticated_user_cannot_view_audit_logs(self):
        response = self.client.get(
            "/admin/management/audit-logs",
        )

        self.assertEqual(
            response.status_code,
            401,
            response.text,
        )

    def test_super_admin_can_view_audit_logs(self):
        response = self.client.get(
            "/admin/management/audit-logs",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("items", data)
        self.assertIn("total", data)
        self.assertIn("limit", data)
        self.assertIn("offset", data)

    def test_audit_log_details_are_returned_by_api(self):
        expected_details = {
            "field": "email",
            "source": "admin_dashboard",
            "unicode": "বাংলা",
        }

        database.create_audit_log(
            admin_id=self.super_admin_id,
            action="audit_details_test",
            entity_type="admin",
            entity_id="test-admin-123",
            details=expected_details,
        )

        response = self.client.get(
            "/admin/management/audit-logs",
            headers=self.super_headers(),
            params={
                "action": "audit_details_test",
            },
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        data = response.json()

        self.assertEqual(data["total"], 1)
        self.assertEqual(len(data["items"]), 1)

        audit_log = data["items"][0]

        self.assertEqual(
            audit_log["action"],
            "audit_details_test",
        )

        self.assertEqual(
            audit_log["details"],
            expected_details,
        )

        self.assertNotIn("details_json", audit_log)

    def test_normal_admin_can_view_audit_logs(self):
        response = self.client.get(
            "/admin/management/audit-logs",
            headers=self.admin_headers(),
        )

        self.assertEqual(response.status_code, 200)

    def test_support_cannot_view_audit_logs(self):
        response = self.client.get(
            "/admin/management/audit-logs",
            headers=self.support_headers(),
        )

        self.assertEqual(response.status_code, 403)

    def test_audit_logging_failure_does_not_rollback_admin_creation(self):
        with patch(
            "app.api.admin_management.create_audit_log",
            side_effect=sqlite3.OperationalError("Audit database unavailable"),
        ):
            response = self.client.post(
                "/admin/management",
                headers=self.super_headers(),
                json=self.create_admin_payload(
                    email="auditfailure@shopbd.com",
                ),
            )

        self.assertEqual(response.status_code, 201, response.text)

        created = database.get_admin_by_email(
            "auditfailure@shopbd.com",
        )

        self.assertIsNotNone(created)


if __name__ == "__main__":
    unittest.main()
