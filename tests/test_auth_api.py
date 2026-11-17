import sqlite3
import unittest
from datetime import timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from main import app


class BaseAuthTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def make_customer(self, **overrides):
        customer = {
            "customer_id": "test-customer-id",
            "full_name": "Test Customer",
            "email": "customer@example.com",
            "password_hash": "hashed-password",
            "is_active": True,
            "created_at": "2026-11-04T06:14:53+00:00",
        }
        customer.update(overrides)
        return customer


# ============================================================
# CUSTOMER REGISTRATION TESTS
# ============================================================


class TestRegistrationAPI(BaseAuthTest):
    @patch("app.api.auth.create_customer")
    @patch("app.api.auth.get_customer_by_email")
    def test_customer_registration_success(
        self,
        mock_get_customer,
        mock_create_customer,
    ):
        mock_get_customer.return_value = None
        mock_create_customer.return_value = "test-customer-id"

        response = self.client.post(
            "/auth/register",
            json={
                "full_name": "Test Customer",
                "email": "customer@example.com",
                "password": "ShopBD@12345",
            },
        )

        self.assertEqual(response.status_code, 201)

        data = response.json()

        self.assertEqual(data["customer_id"], "test-customer-id")
        self.assertEqual(data["email"], "customer@example.com")

        self.assertNotIn("password", data)
        self.assertNotIn("password_hash", data)

        mock_create_customer.assert_called_once()

        saved_hash = mock_create_customer.call_args.kwargs["password_hash"]

        self.assertNotEqual(saved_hash, "ShopBD@12345")

    @patch("app.api.auth.get_customer_by_email")
    def test_duplicate_email_rejected(self, mock_get_customer):
        mock_get_customer.return_value = self.make_customer()

        response = self.client.post(
            "/auth/register",
            json={
                "full_name": "Another Customer",
                "email": "customer@example.com",
                "password": "ShopBD@12345",
            },
        )

        self.assertEqual(response.status_code, 409)

    def test_invalid_email_rejected(self):
        response = self.client.post(
            "/auth/register",
            json={
                "full_name": "Test Customer",
                "email": "invalid-email",
                "password": "ShopBD@12345",
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_short_password_rejected(self):
        response = self.client.post(
            "/auth/register",
            json={
                "full_name": "Test Customer",
                "email": "customer@example.com",
                "password": "123",
            },
        )

        self.assertEqual(response.status_code, 422)


# ============================================================
# CUSTOMER LOGIN TESTS
# ============================================================


class TestLoginAPI(BaseAuthTest):
    @patch("app.api.auth.create_access_token")
    @patch("app.api.auth.verify_password")
    @patch("app.api.auth.get_customer_by_email")
    def test_customer_login_success(
        self,
        mock_get_customer,
        mock_verify_password,
        mock_create_token,
    ):
        mock_get_customer.return_value = self.make_customer()
        mock_verify_password.return_value = True
        mock_create_token.return_value = "test-access-token"

        response = self.client.post(
            "/auth/login",
            json={
                "email": "customer@example.com",
                "password": "ShopBD@12345",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["access_token"], "test-access-token")
        self.assertEqual(data["token_type"], "bearer")
        self.assertGreater(data["expires_in"], 0)

        mock_verify_password.assert_called_once_with(
            "ShopBD@12345",
            "hashed-password",
        )

        mock_create_token.assert_called_once_with(data={"sub": "test-customer-id"})

    @patch("app.api.auth.get_customer_by_email")
    def test_unknown_email_rejected(self, mock_get_customer):
        mock_get_customer.return_value = None

        response = self.client.post(
            "/auth/login",
            json={
                "email": "unknown@example.com",
                "password": "ShopBD@12345",
            },
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json()["detail"],
            "Incorrect email or password.",
        )

    @patch("app.api.auth.verify_password")
    @patch("app.api.auth.get_customer_by_email")
    def test_wrong_password_rejected(
        self,
        mock_get_customer,
        mock_verify_password,
    ):
        mock_get_customer.return_value = self.make_customer()
        mock_verify_password.return_value = False

        response = self.client.post(
            "/auth/login",
            json={
                "email": "customer@example.com",
                "password": "WrongPassword123",
            },
        )

        self.assertEqual(response.status_code, 401)

    @patch("app.api.auth.get_customer_by_email")
    def test_inactive_customer_login_rejected(self, mock_get_customer):
        mock_get_customer.return_value = self.make_customer(is_active=False)

        with patch("app.api.auth.verify_password", return_value=True):
            response = self.client.post(
                "/auth/login",
                json={
                    "email": "customer@example.com",
                    "password": "ShopBD@12345",
                },
            )

        self.assertEqual(response.status_code, 403)

    @patch("app.api.auth.get_customer_by_email")
    def test_database_error_during_login(self, mock_get_customer):
        mock_get_customer.side_effect = sqlite3.OperationalError("Database unavailable")

        response = self.client.post(
            "/auth/login",
            json={
                "email": "customer@example.com",
                "password": "ShopBD@12345",
            },
        )

        self.assertEqual(response.status_code, 503)


# ============================================================
# CUSTOMER PROFILE / JWT AUTHENTICATION TESTS
# ============================================================


class TestCustomerProfileAPI(BaseAuthTest):
    def get_valid_token(self):
        return create_access_token(data={"sub": "test-customer-id"})

    @patch("app.api.dependencies.get_customer_by_id")
    def test_valid_token_returns_customer_profile(
        self,
        mock_get_customer,
    ):
        mock_get_customer.return_value = self.make_customer()

        token = self.get_valid_token()

        response = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["customer_id"], "test-customer-id")
        self.assertEqual(data["full_name"], "Test Customer")
        self.assertEqual(data["email"], "customer@example.com")
        self.assertTrue(data["is_active"])

        self.assertNotIn("password_hash", data)
        self.assertNotIn("password", data)

        mock_get_customer.assert_called_once_with("test-customer-id")

    def test_missing_token_rejected(self):
        response = self.client.get("/auth/me")

        self.assertEqual(response.status_code, 401)

    def test_invalid_token_rejected(self):
        response = self.client.get(
            "/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )

        self.assertEqual(response.status_code, 401)

    def test_expired_token_rejected(self):
        expired_token = create_access_token(
            data={"sub": "test-customer-id"},
            expires_delta=timedelta(seconds=-10),
        )

        response = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )

        self.assertEqual(response.status_code, 401)

    @patch("app.api.dependencies.get_customer_by_id")
    def test_nonexistent_customer_rejected(
        self,
        mock_get_customer,
    ):
        mock_get_customer.return_value = None

        token = self.get_valid_token()

        response = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(response.status_code, 401)

    @patch("app.api.dependencies.get_customer_by_id")
    def test_inactive_customer_profile_forbidden(
        self,
        mock_get_customer,
    ):
        mock_get_customer.return_value = self.make_customer(is_active=False)

        token = self.get_valid_token()

        response = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
