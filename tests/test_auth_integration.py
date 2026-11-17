import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.core.security import verify_password
from app.db import database
from main import app


class TestAuthIntegration(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "integration_test.db"

        self.db_patcher = patch.object(database, "DB_PATH", self.db_path)
        self.jwt_patcher = patch.object(
            settings,
            "JWT_SECRET_KEY",
            SecretStr("integration-test-secret-key-123456789"),
        )

        self.db_patcher.start()
        self.jwt_patcher.start()

        database.init_db()

        self.client = TestClient(app)
        self.client.__enter__()

        self.email = "integration@example.com"
        self.password = "StrongPass123!"

        self.register_customer()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.jwt_patcher.stop()
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def register_customer(self):
        return self.client.post(
            "/auth/register",
            json={
                "full_name": "Integration Customer",
                "email": self.email,
                "password": self.password,
            },
        )

    def login_customer(self):
        return self.client.post(
            "/auth/login",
            json={
                "email": self.email,
                "password": self.password,
            },
        )

    def test_registration_creates_real_database_customer(self):
        response = self.client.get("/auth/me")
        self.assertEqual(response.status_code, 401)

        customer = database.get_customer_by_email(self.email)

        self.assertIsNotNone(customer)
        self.assertEqual(customer["email"], self.email)
        self.assertEqual(customer["full_name"], "Integration Customer")

    def test_password_is_stored_as_argon2_hash(self):
        customer = database.get_customer_by_email(self.email)

        self.assertNotEqual(customer["password_hash"], self.password)
        self.assertTrue(verify_password(self.password, customer["password_hash"]))

    def test_duplicate_registration_returns_409(self):
        response = self.register_customer()
        self.assertEqual(response.status_code, 409)

    def test_login_returns_real_jwt(self):
        response = self.login_customer()
        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["token_type"], "bearer")
        self.assertTrue(data["access_token"])
        self.assertGreater(data["expires_in"], 0)

        payload = jwt.decode(
            data["access_token"],
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithms=[settings.JWT_ALGORITHM],
        )

        self.assertIn("sub", payload)
        self.assertIn("exp", payload)

    def test_login_with_wrong_password_returns_401(self):
        response = self.client.post(
            "/auth/login",
            json={
                "email": self.email,
                "password": "WrongPassword123!",
            },
        )
        self.assertEqual(response.status_code, 401)

    def test_login_with_unknown_email_returns_401(self):
        response = self.client.post(
            "/auth/login",
            json={
                "email": "unknown@example.com",
                "password": self.password,
            },
        )
        self.assertEqual(response.status_code, 401)

    def test_authenticated_customer_can_access_profile(self):
        login_response = self.login_customer()
        self.assertEqual(login_response.status_code, 200)

        token = login_response.json()["access_token"]

        response = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(response.status_code, 200)

        profile = response.json()

        self.assertEqual(profile["email"], self.email)
        self.assertEqual(profile["full_name"], "Integration Customer")
        self.assertTrue(profile["is_active"])
        self.assertNotIn("password_hash", profile)

    def test_profile_rejects_missing_token(self):
        response = self.client.get("/auth/me")
        self.assertEqual(response.status_code, 401)

    def test_profile_rejects_invalid_jwt(self):
        response = self.client.get(
            "/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        self.assertEqual(response.status_code, 401)

    def test_profile_rejects_expired_jwt(self):
        customer = database.get_customer_by_email(self.email)

        expired_token = jwt.encode(
            {
                "sub": str(customer["customer_id"]),
                "iat": datetime.now(UTC) - timedelta(hours=2),
                "exp": datetime.now(UTC) - timedelta(hours=1),
            },
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithm=settings.JWT_ALGORITHM,
        )

        response = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )

        self.assertEqual(response.status_code, 401)

    def test_inactive_customer_cannot_login(self):
        customer = database.get_customer_by_email(self.email)

        with database.get_db_connection() as connection:
            connection.execute(
                """
                UPDATE customers
                SET is_active = 0
                WHERE customer_id = ?
                """,
                (customer["customer_id"],),
            )

        response = self.login_customer()
        self.assertEqual(response.status_code, 403)

    def test_existing_token_is_rejected_after_account_deactivation(self):
        login_response = self.login_customer()
        self.assertEqual(login_response.status_code, 200)

        token = login_response.json()["access_token"]
        customer = database.get_customer_by_email(self.email)

        with database.get_db_connection() as connection:
            connection.execute(
                """
                UPDATE customers
                SET is_active = 0
                WHERE customer_id = ?
                """,
                (customer["customer_id"],),
            )

        response = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
