
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.core.security import hash_password
from app.db import database
from main import app


class TestAdminAuthAPI(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.db_path = Path(self.temp_dir.name) / "admin_auth_test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )

        self.jwt_patcher = patch.object(
            settings,
            "JWT_SECRET_KEY",
            SecretStr("admin-test-secret-key-1234567890"),
        )

        self.db_patcher.start()
        self.jwt_patcher.start()

        database.init_db()

        self.client = TestClient(app)
        self.client.__enter__()

        self.email = "admin@shopbd.com"
        self.password = "StrongAdminPass123!"

        self.admin_id = database.create_admin(
            full_name="ShopBD Admin",
            email=self.email,
            password_hash=hash_password(self.password),
            role="super_admin",
        )

    def tearDown(self):
        self.client.__exit__(None, None, None)

        self.jwt_patcher.stop()
        self.db_patcher.stop()

        self.temp_dir.cleanup()

    # ========================================================
    # HELPER METHODS
    # ========================================================

    def login_admin(self):
        return self.client.post(
            "/admin/auth/login",
            json={
                "email": self.email,
                "password": self.password,
            },
        )

    def register_customer(self):
        return self.client.post(
            "/auth/register",
            json={
                "full_name": "Test Customer",
                "email": "customer@shopbd.com",
                "password": "StrongCustomer123!",
            },
        )

    def login_customer(self):
        return self.client.post(
            "/auth/login",
            json={
                "email": "customer@shopbd.com",
                "password": "StrongCustomer123!",
            },
        )

    def get_audit_actions(self):
        with database.get_db_connection() as connection:
            rows = connection.execute(
                """
                SELECT action
                FROM admin_audit_logs
                WHERE admin_id = ?
                ORDER BY created_at
                """,
                (self.admin_id,),
            ).fetchall()

        return [row["action"] for row in rows]

    # ========================================================
    # ADMIN LOGIN TESTS
    # ========================================================

    def test_admin_login_success(self):

        response = self.login_admin()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(data["access_token"])
        self.assertEqual(data["token_type"], "bearer")
        self.assertGreater(data["expires_in"], 0)

        self.assertEqual(data["admin_id"], self.admin_id)
        self.assertEqual(data["email"], self.email)
        self.assertEqual(data["full_name"], "ShopBD Admin")
        self.assertEqual(data["role"], "super_admin")

        payload = jwt.decode(
            data["access_token"],
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithms=[settings.JWT_ALGORITHM],
        )

        self.assertEqual(payload["sub"], self.admin_id)
        self.assertEqual(payload["purpose"], "admin")

        self.assertIn("admin_login_success", self.get_audit_actions())

    def test_admin_login_normalizes_email(self):

        response = self.client.post(
            "/admin/auth/login",
            json={
                "email": "  ADMIN@SHOPBD.COM  ",
                "password": self.password,
            },
        )

        self.assertEqual(response.status_code, 200)

    def test_admin_login_wrong_password(self):

        response = self.client.post(
            "/admin/auth/login",
            json={
                "email": self.email,
                "password": "WrongPassword123!",
            },
        )

        self.assertEqual(response.status_code, 401)

        self.assertIn(
            "admin_login_failed",
            self.get_audit_actions(),
        )

    def test_admin_login_unknown_email(self):

        response = self.client.post(
            "/admin/auth/login",
            json={
                "email": "unknown@shopbd.com",
                "password": self.password,
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_inactive_admin_cannot_login(self):

        with database.get_db_connection() as connection:
            connection.execute(
                """
                UPDATE admins
                SET is_active = 0
                WHERE admin_id = ?
                """,
                (self.admin_id,),
            )

        response = self.login_admin()

        self.assertEqual(response.status_code, 403)

        self.assertIn(
            "admin_login_blocked",
            self.get_audit_actions(),
        )

    def test_database_error_during_admin_login(self):

        with patch(
            "app.api.admin_auth.get_admin_by_email",
            side_effect=sqlite3.OperationalError(
                "Database unavailable"
            ),
        ):
            response = self.login_admin()

        self.assertEqual(response.status_code, 503)

    # ========================================================
    # ADMIN PROFILE TESTS
    # ========================================================

    def test_authenticated_admin_can_access_profile(self):

        login_response = self.login_admin()

        self.assertEqual(login_response.status_code, 200)

        token = login_response.json()["access_token"]

        response = self.client.get(
            "/admin/auth/me",
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

        self.assertEqual(response.status_code, 200)

        profile = response.json()

        self.assertEqual(profile["admin_id"], self.admin_id)
        self.assertEqual(profile["email"], self.email)
        self.assertEqual(profile["full_name"], "ShopBD Admin")
        self.assertEqual(profile["role"], "super_admin")
        self.assertTrue(profile["is_active"])

        self.assertNotIn("password_hash", profile)

    def test_admin_profile_rejects_missing_token(self):

        response = self.client.get("/admin/auth/me")

        self.assertEqual(response.status_code, 401)

    def test_admin_profile_rejects_invalid_token(self):

        response = self.client.get(
            "/admin/auth/me",
            headers={
                "Authorization": "Bearer invalid.jwt.token",
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_admin_profile_rejects_inactive_admin(self):

        login_response = self.login_admin()

        token = login_response.json()["access_token"]

        with database.get_db_connection() as connection:
            connection.execute(
                """
                UPDATE admins
                SET is_active = 0
                WHERE admin_id = ?
                """,
                (self.admin_id,),
            )

        response = self.client.get(
            "/admin/auth/me",
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

        self.assertEqual(response.status_code, 403)

    # ========================================================
    # CUSTOMER AND ADMIN JWT ISOLATION TESTS
    # ========================================================

    def test_customer_token_cannot_access_admin_profile(self):

        self.register_customer()

        login_response = self.login_customer()

        self.assertEqual(login_response.status_code, 200)

        customer_token = login_response.json()["access_token"]

        response = self.client.get(
            "/admin/auth/me",
            headers={
                "Authorization": f"Bearer {customer_token}",
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_admin_token_cannot_access_customer_profile(self):

        login_response = self.login_admin()

        admin_token = login_response.json()["access_token"]

        response = self.client.get(
            "/auth/me",
            headers={
                "Authorization": f"Bearer {admin_token}",
            },
        )

        self.assertEqual(response.status_code, 401)

    # ========================================================
    # ADMIN REGISTRATION ISOLATION TEST
    # ========================================================

    def test_customer_registration_does_not_create_admin(self):

        response = self.client.post(
            "/auth/register",
            json={
                "full_name": "New Customer",
                "email": "newcustomer@shopbd.com",
                "password": "StrongCustomer123!",
            },
        )

        self.assertEqual(response.status_code, 201)

        admin = database.get_admin_by_email(
            "newcustomer@shopbd.com"
        )

        self.assertIsNone(admin)


if __name__ == "__main__":
    unittest.main()
