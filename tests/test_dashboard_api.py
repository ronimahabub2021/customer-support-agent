import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.core.security import hash_password
from app.db import database
from main import app


class TestDashboardAPI(unittest.TestCase):
    BASE_URL = "/admin/dashboard/summary"

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.db_path = Path(self.temp_dir.name) / "dashboard_api_test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )

        self.jwt_patcher = patch.object(
            settings,
            "JWT_SECRET_KEY",
            SecretStr("dashboard-api-test-secret-123456"),
        )

        self.db_patcher.start()
        self.jwt_patcher.start()

        database.init_db()

        self.client = TestClient(app)
        self.client.__enter__()

        # Create test admins

        self.super_email = "super@example.com"
        self.super_password = "StrongSuperPass123!"

        self.admin_email = "admin@example.com"
        self.admin_password = "StrongAdminPass123!"

        self.support_email = "support@example.com"
        self.support_password = "StrongSupportPass123!"

        self.super_admin_id = database.create_admin(
            full_name="Dashboard Super Admin",
            email=self.super_email,
            password_hash=hash_password(self.super_password),
            role="super_admin",
        )

        self.admin_id = database.create_admin(
            full_name="Dashboard Admin",
            email=self.admin_email,
            password_hash=hash_password(self.admin_password),
            role="admin",
        )

        self.support_id = database.create_admin(
            full_name="Dashboard Support",
            email=self.support_email,
            password_hash=hash_password(self.support_password),
            role="support",
        )

        # Obtain real JWT tokens through login API

        self.super_token = self.login_admin(
            self.super_email,
            self.super_password,
        )

        self.admin_token = self.login_admin(
            self.admin_email,
            self.admin_password,
        )

        self.support_token = self.login_admin(
            self.support_email,
            self.support_password,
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

    def auth_headers(self, token):

        return {
            "Authorization": f"Bearer {token}",
        }

    def find_sensitive_keys(self, data):

        forbidden_keys = {
            "password_hash",
            "phone",
            "address",
            "customer_id",
            "admin_id",
            "ip_address",
        }

        found = []

        if isinstance(data, dict):
            for key, value in data.items():
                if key in forbidden_keys:
                    found.append(key)

                found.extend(self.find_sensitive_keys(value))

        elif isinstance(data, list):
            for item in data:
                found.extend(self.find_sensitive_keys(item))

        return found

    # ========================================================
    # SUPER ADMIN ACCESS
    # ========================================================

    def test_super_admin_can_access_dashboard(self):

        response = self.client.get(
            self.BASE_URL,
            headers=self.auth_headers(self.super_token),
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

    # ========================================================
    # NORMAL ADMIN ACCESS
    # ========================================================

    def test_admin_can_access_dashboard(self):

        response = self.client.get(
            self.BASE_URL,
            headers=self.auth_headers(self.admin_token),
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

    # ========================================================
    # SUPPORT ACCESS DENIED
    # ========================================================

    def test_support_cannot_access_dashboard(self):

        response = self.client.get(
            self.BASE_URL,
            headers=self.auth_headers(self.support_token),
        )

        self.assertEqual(
            response.status_code,
            403,
            response.text,
        )

    # ========================================================
    # AUTHENTICATION TESTS
    # ========================================================

    def test_missing_token_returns_401(self):

        response = self.client.get(self.BASE_URL)

        self.assertEqual(response.status_code, 401)

    def test_invalid_token_returns_401(self):

        response = self.client.get(
            self.BASE_URL,
            headers={
                "Authorization": "Bearer invalid.jwt.token",
            },
        )

        self.assertEqual(response.status_code, 401)

    # ========================================================
    # QUERY VALIDATION
    # ========================================================

    def test_recent_limit_zero_returns_422(self):

        response = self.client.get(
            self.BASE_URL,
            params={"recent_limit": 0},
            headers=self.auth_headers(self.admin_token),
        )

        self.assertEqual(response.status_code, 422)

    def test_recent_limit_above_maximum_returns_422(self):

        response = self.client.get(
            self.BASE_URL,
            params={"recent_limit": 21},
            headers=self.auth_headers(self.admin_token),
        )

        self.assertEqual(response.status_code, 422)

    def test_recent_limit_one_is_accepted(self):

        response = self.client.get(
            self.BASE_URL,
            params={"recent_limit": 1},
            headers=self.auth_headers(self.admin_token),
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        data = response.json()

        self.assertLessEqual(
            len(data["recent_orders"]),
            1,
        )

        self.assertLessEqual(
            len(data["recent_activities"]),
            1,
        )

    # ========================================================
    # RESPONSE STRUCTURE
    # ========================================================

    def test_dashboard_response_has_expected_structure(self):

        response = self.client.get(
            self.BASE_URL,
            headers=self.auth_headers(self.admin_token),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("customers", data)
        self.assertIn("admins", data)
        self.assertIn("orders", data)
        self.assertIn("recent_orders", data)
        self.assertIn("recent_activities", data)

        self.assertIn("total", data["customers"])
        self.assertIn("active", data["customers"])

        self.assertIn("active", data["admins"])

        self.assertIn("total", data["orders"])
        self.assertIn("by_status", data["orders"])
        self.assertIn(
            "total_order_value",
            data["orders"],
        )

    # ========================================================
    # RECENT ADMIN ACTIVITY ACTION FIELD
    # ========================================================

    def test_recent_activity_contains_correct_action(self):

        database.create_audit_log(
            admin_id=self.admin_id,
            action="admin_created",
            entity_type="admin",
            entity_id="test-entity",
            details={"source": "dashboard_regression_test"},
        )

        response = self.client.get(
            self.BASE_URL,
            headers=self.auth_headers(self.admin_token),
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        data = response.json()

        matching_activities = [
            item
            for item in data["recent_activities"]
            if item["action"] == "admin_created"
        ]

        self.assertEqual(
            len(matching_activities),
            1,
        )

        activity = matching_activities[0]

        self.assertEqual(
            activity["admin_name"],
            "Dashboard Admin",
        )

        self.assertEqual(
            activity["action"],
            "admin_created",
        )

        self.assertEqual(
            activity["entity_type"],
            "admin",
        )

        self.assertIn(
            "created_at",
            activity,
        )

    # ========================================================
    # SENSITIVE DATA PROTECTION
    # ========================================================

    def test_dashboard_does_not_expose_sensitive_data(self):

        response = self.client.get(
            self.BASE_URL,
            headers=self.auth_headers(self.super_token),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        sensitive_keys = self.find_sensitive_keys(data)

        self.assertEqual(
            sensitive_keys,
            [],
            f"Sensitive fields exposed: {sensitive_keys}",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
