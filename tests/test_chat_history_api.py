import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class TestChatHistoryAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

        self.session_id = "test-session-001"
        self.guest_token = "valid-guest-session-token"

    def _mock_session(self, owner=None, exists=True):
        self.p_exists = patch(
            "app.api.chat.session_exists",
            return_value=exists,
        )
        self.p_owner = patch(
            "app.api.chat.get_session_customer_id",
            return_value=owner,
        )
        self.p_verify = patch(
            "app.api.chat.verify_session_token",
            return_value=True,
        )
        self.p_history = patch(
            "app.api.chat.get_recent_messages",
            return_value=[
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Welcome to ShopBD"},
            ],
        )

        self.mock_exists = self.p_exists.start()
        self.mock_owner = self.p_owner.start()
        self.mock_verify = self.p_verify.start()
        self.mock_history = self.p_history.start()

        self.addCleanup(self.p_exists.stop)
        self.addCleanup(self.p_owner.stop)
        self.addCleanup(self.p_verify.stop)
        self.addCleanup(self.p_history.stop)

    def _get_as_customer(
        self,
        customer_id,
        token="valid-jwt",
    ):
        with (
            patch(
                "app.api.dependencies.decode_access_token",
                return_value={"sub": customer_id},
            ),
            patch(
                "app.api.dependencies.get_customer_by_id",
                return_value={
                    "customer_id": customer_id,
                    "is_active": True,
                    "password_hash": "test-hash",
                },
            ),
        ):
            return self.client.get(
                "/chat/history",
                params={"session_id": self.session_id},
                headers={
                    "Authorization": f"Bearer {token}",
                },
            )

    # ================================================
    # GUEST SESSION TESTS
    # ================================================

    def test_guest_can_access_history_with_valid_token(self):
        self._mock_session(owner=None)

        response = self.client.get(
            "/chat/history",
            params={"session_id": self.session_id},
            headers={
                "X-Chat-Session-Token": self.guest_token,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["session_id"], self.session_id)
        self.assertEqual(len(data["messages"]), 2)

        self.assertEqual(
            data["messages"][0]["content"],
            "Hello",
        )

        self.assertEqual(
            data["messages"][1]["content"],
            "Welcome to ShopBD",
        )

        self.mock_verify.assert_called_once_with(
            self.session_id,
            self.guest_token,
        )

    def test_guest_without_token_is_rejected(self):
        self._mock_session(owner=None)

        response = self.client.get(
            "/chat/history",
            params={"session_id": self.session_id},
        )

        self.assertEqual(response.status_code, 403)
        self.mock_verify.assert_not_called()
        self.mock_history.assert_not_called()

    def test_guest_with_invalid_token_is_rejected(self):
        self._mock_session(owner=None)
        self.mock_verify.return_value = False

        response = self.client.get(
            "/chat/history",
            params={"session_id": self.session_id},
            headers={
                "X-Chat-Session-Token": "invalid-token",
            },
        )

        self.assertEqual(response.status_code, 403)
        self.mock_history.assert_not_called()

    def test_guest_cannot_access_registered_customer_history(self):
        self._mock_session(owner="customer-A")

        response = self.client.get(
            "/chat/history",
            params={"session_id": self.session_id},
            headers={
                "X-Chat-Session-Token": self.guest_token,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.mock_verify.assert_not_called()
        self.mock_history.assert_not_called()

    # ================================================
    # REGISTERED CUSTOMER TESTS
    # ================================================

    def test_customer_can_access_own_history(self):
        self._mock_session(owner="customer-A")

        response = self._get_as_customer("customer-A")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["session_id"],
            self.session_id,
        )

        self.assertEqual(
            len(response.json()["messages"]),
            2,
        )

        self.mock_verify.assert_not_called()

    def test_customer_cannot_access_another_customer_history(self):
        self._mock_session(owner="customer-B")

        response = self._get_as_customer("customer-A")

        self.assertEqual(response.status_code, 403)
        self.mock_history.assert_not_called()

    # ================================================
    # JWT SECURITY TESTS
    # ================================================

    def test_invalid_jwt_does_not_fall_back_to_guest(self):
        self._mock_session(owner=None)

        with patch(
            "app.api.dependencies.decode_access_token",
            side_effect=ValueError("Invalid token"),
        ):
            response = self.client.get(
                "/chat/history",
                params={"session_id": self.session_id},
                headers={
                    "Authorization": "Bearer invalid-token",
                    "X-Chat-Session-Token": self.guest_token,
                },
            )

        self.assertEqual(response.status_code, 401)
        self.mock_verify.assert_not_called()
        self.mock_history.assert_not_called()

    # ================================================
    # SESSION VALIDATION TESTS
    # ================================================

    def test_unknown_session_returns_404(self):
        self._mock_session(exists=False)

        response = self.client.get(
            "/chat/history",
            params={"session_id": self.session_id},
            headers={
                "X-Chat-Session-Token": self.guest_token,
            },
        )

        self.assertEqual(response.status_code, 404)
        self.mock_history.assert_not_called()

    def test_missing_session_id_returns_422(self):
        response = self.client.get("/chat/history")

        self.assertEqual(response.status_code, 422)

    # ================================================
    # DATABASE FAILURE TESTS
    # ================================================

    def test_database_history_failure_returns_503(self):
        self._mock_session(owner=None)

        self.mock_history.side_effect = sqlite3.OperationalError("Database is locked")

        response = self.client.get(
            "/chat/history",
            params={"session_id": self.session_id},
            headers={
                "X-Chat-Session-Token": self.guest_token,
            },
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Chat service is temporarily unavailable.",
        )


if __name__ == "__main__":
    unittest.main()
