import sqlite3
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


class TestCustomerManagementAPI(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "customer_api_test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )

        self.jwt_patcher = patch.object(
            settings,
            "JWT_SECRET_KEY",
            SecretStr("customer-api-test-secret-1234567"),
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

    def create_test_customer(
        self,
        full_name="Test Customer",
        email="customer@example.com",
    ):
        customer_id = database.create_customer(
            full_name=full_name,
            email=email,
            password_hash="test-customer-password-hash",
        )

        return customer_id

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

    # ========================================================
    # CUSTOMER LIST TESTS
    # ========================================================

    def test_super_admin_can_list_customers(self):
        self.create_test_customer()

        response = self.client.get(
            "/admin/customers",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200, response.text)

        data = response.json()

        self.assertEqual(data["total"], 1)
        self.assertEqual(len(data["items"]), 1)
        self.assertIn("customer_id", data["items"][0])

    def test_normal_admin_can_list_customers(self):
        self.create_test_customer()

        response = self.client.get(
            "/admin/customers",
            headers=self.admin_headers(),
        )

        self.assertEqual(response.status_code, 200, response.text)

    def test_support_cannot_list_customers(self):
        response = self.client.get(
            "/admin/customers",
            headers=self.support_headers(),
        )

        self.assertEqual(response.status_code, 403)

    def test_customer_list_never_exposes_password_hash(self):
        self.create_test_customer()

        response = self.client.get(
            "/admin/customers",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        for customer in response.json()["items"]:
            self.assertNotIn("password_hash", customer)

    def test_customer_list_supports_search(self):
        self.create_test_customer(
            full_name="Rahim Ahmed",
            email="rahim@example.com",
        )

        self.create_test_customer(
            full_name="Karim Ahmed",
            email="karim@example.com",
        )

        response = self.client.get(
            "/admin/customers",
            params={"search": "Rahim"},
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)
        self.assertEqual(
            data["items"][0]["full_name"],
            "Rahim Ahmed",
        )

    def test_customer_list_supports_status_filter(self):
        inactive_customer_id = self.create_test_customer(
            full_name="Inactive Customer",
            email="inactive@example.com",
        )

        self.create_test_customer(
            full_name="Active Customer",
            email="active@example.com",
        )

        database.update_customer_status(
            inactive_customer_id,
            False,
        )

        response = self.client.get(
            "/admin/customers",
            params={"is_active": "false"},
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)
        self.assertFalse(data["items"][0]["is_active"])

    def test_customer_list_supports_pagination(self):
        self.create_test_customer(
            "Customer One",
            "one@example.com",
        )

        self.create_test_customer(
            "Customer Two",
            "two@example.com",
        )

        self.create_test_customer(
            "Customer Three",
            "three@example.com",
        )

        response = self.client.get(
            "/admin/customers",
            params={
                "limit": 2,
                "offset": 1,
            },
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 3)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["limit"], 2)
        self.assertEqual(data["offset"], 1)

    def test_customer_list_rejects_invalid_limit(self):
        response = self.client.get(
            "/admin/customers",
            params={"limit": 101},
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 422)

    # ========================================================
    # CUSTOMER DETAILS TESTS
    # ========================================================

    def test_super_admin_can_view_customer_details(self):
        customer_id = self.create_test_customer()

        response = self.client.get(
            f"/admin/customers/{customer_id}",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 200, response.text)

        data = response.json()

        self.assertEqual(data["customer_id"], customer_id)
        self.assertEqual(data["email"], "customer@example.com")
        self.assertNotIn("password_hash", data)

    def test_normal_admin_can_view_customer_details(self):
        customer_id = self.create_test_customer()

        response = self.client.get(
            f"/admin/customers/{customer_id}",
            headers=self.admin_headers(),
        )

        self.assertEqual(response.status_code, 200)

    def test_support_cannot_view_customer_details(self):
        customer_id = self.create_test_customer()

        response = self.client.get(
            f"/admin/customers/{customer_id}",
            headers=self.support_headers(),
        )

        self.assertEqual(response.status_code, 403)

    def test_unknown_customer_details_returns_404(self):
        response = self.client.get(
            "/admin/customers/unknown-customer-id",
            headers=self.super_headers(),
        )

        self.assertEqual(response.status_code, 404)

    # ========================================================
    # CUSTOMER STATUS UPDATE TESTS
    # ========================================================

    def test_super_admin_can_deactivate_customer(self):
        customer_id = self.create_test_customer()

        response = self.client.patch(
            f"/admin/customers/{customer_id}/status",
            headers=self.super_headers(),
            json={
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 200, response.text)

        data = response.json()

        self.assertFalse(data["customer"]["is_active"])
        self.assertEqual(
            data["message"],
            "Customer account deactivated successfully.",
        )

        self.assertNotIn(
            "password_hash",
            data["customer"],
        )

        customer = database.get_customer_details(customer_id)

        self.assertFalse(customer["is_active"])

    def test_super_admin_can_activate_customer(self):
        customer_id = self.create_test_customer()

        database.update_customer_status(
            customer_id,
            False,
        )

        response = self.client.patch(
            f"/admin/customers/{customer_id}/status",
            headers=self.super_headers(),
            json={
                "is_active": True,
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["customer"]["is_active"])

    def test_normal_admin_cannot_update_customer_status(self):
        customer_id = self.create_test_customer()

        response = self.client.patch(
            f"/admin/customers/{customer_id}/status",
            headers=self.admin_headers(),
            json={
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 403)

        customer = database.get_customer_details(customer_id)

        self.assertTrue(customer["is_active"])

    def test_support_cannot_update_customer_status(self):
        customer_id = self.create_test_customer()

        response = self.client.patch(
            f"/admin/customers/{customer_id}/status",
            headers=self.support_headers(),
            json={
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_update_unknown_customer_returns_404(self):
        response = self.client.patch(
            "/admin/customers/unknown-customer-id/status",
            headers=self.super_headers(),
            json={
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_status_update_rejects_invalid_payload(self):
        customer_id = self.create_test_customer()

        response = self.client.patch(
            f"/admin/customers/{customer_id}/status",
            headers=self.super_headers(),
            json={
                "is_active": "not-a-boolean",
            },
        )

        self.assertEqual(response.status_code, 422)

    # ========================================================
    # AUDIT LOG TESTS
    # ========================================================

    def test_customer_status_update_creates_audit_log(self):
        customer_id = self.create_test_customer()

        response = self.client.patch(
            f"/admin/customers/{customer_id}/status",
            headers=self.super_headers(),
            json={
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 200)

        logs = database.get_audit_logs(
            action="customer_status_updated",
            entity_type="customer",
        )

        self.assertGreaterEqual(logs["total"], 1)

        matching_logs = [
            item for item in logs["items"] if item["entity_id"] == customer_id
        ]

        self.assertTrue(matching_logs)

    def test_audit_logging_failure_does_not_rollback_status_update(self):
        customer_id = self.create_test_customer()

        with patch(
            "app.api.customer_management.create_audit_log",
            side_effect=sqlite3.OperationalError("Audit database unavailable"),
        ):
            response = self.client.patch(
                f"/admin/customers/{customer_id}/status",
                headers=self.super_headers(),
                json={
                    "is_active": False,
                },
            )

        self.assertEqual(response.status_code, 200, response.text)

        customer = database.get_customer_details(customer_id)

        self.assertFalse(customer["is_active"])

    # ========================================================
    # AUTHENTICATION TESTS
    # ========================================================

    def test_customer_list_requires_authentication(self):
        response = self.client.get(
            "/admin/customers",
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_details_requires_authentication(self):
        customer_id = self.create_test_customer()

        response = self.client.get(
            f"/admin/customers/{customer_id}",
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_status_update_requires_authentication(self):
        customer_id = self.create_test_customer()

        response = self.client.patch(
            f"/admin/customers/{customer_id}/status",
            json={
                "is_active": False,
            },
        )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
