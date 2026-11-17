import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.dependencies import get_optional_current_customer
from main import app


class TestChatHandoffAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

        self.original_overrides = app.dependency_overrides.copy()

        self.session_exists_patcher = patch(
            "app.api.chat.session_exists",
            return_value=True,
        )
        self.session_exists = self.session_exists_patcher.start()

        self.session_customer_patcher = patch(
            "app.api.chat.get_session_customer_id",
            return_value=None,
        )
        self.get_session_customer_id = self.session_customer_patcher.start()

        self.verify_token_patcher = patch(
            "app.api.chat.verify_session_token",
            return_value=True,
        )
        self.verify_session_token = self.verify_token_patcher.start()

        self.create_handoff_patcher = patch(
            "app.api.chat.create_support_conversation_with_message",
            return_value=self.created_result(),
        )
        self.create_handoff = self.create_handoff_patcher.start()

    def tearDown(self):
        self.create_handoff_patcher.stop()
        self.verify_token_patcher.stop()
        self.session_customer_patcher.stop()
        self.session_exists_patcher.stop()

        app.dependency_overrides.clear()
        app.dependency_overrides.update(self.original_overrides)

    @staticmethod
    def created_result():
        return {
            "conversation": {
                "conversation_id": "conversation-test-001",
                "session_id": "test-session-001",
                "status": "open",
                "priority": "normal",
            },
            "message": {
                "message_id": "message-test-001",
                "conversation_id": "conversation-test-001",
                "sender_type": "customer",
                "sender_admin_id": None,
                "content": "I need human support.",
                "created_at": "2026-11-15T12:00:00",
            },
            "created": True,
        }

    def guest_payload(self):
        return {
            "session_id": "test-session-001",
            "session_token": "valid-guest-token",
            "message": "I need human support.",
        }

    def test_guest_handoff_success(self):
        response = self.client.post(
            "/chat/handoff",
            json=self.guest_payload(),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "success")
        self.assertEqual(
            data["conversation_id"],
            "conversation-test-001",
        )
        self.assertEqual(
            data["session_id"],
            "test-session-001",
        )
        self.assertTrue(data["created"])

        self.create_handoff.assert_called_once()

    def test_missing_guest_token_returns_403(self):
        payload = self.guest_payload()
        payload.pop("session_token")

        response = self.client.post(
            "/chat/handoff",
            json=payload,
        )

        self.assertEqual(response.status_code, 403)
        self.create_handoff.assert_not_called()

    def test_invalid_guest_token_returns_403(self):
        self.verify_session_token.return_value = False

        response = self.client.post(
            "/chat/handoff",
            json=self.guest_payload(),
        )

        self.assertEqual(response.status_code, 403)
        self.create_handoff.assert_not_called()

    def test_unknown_session_returns_404(self):
        self.session_exists.return_value = False

        response = self.client.post(
            "/chat/handoff",
            json=self.guest_payload(),
        )

        self.assertEqual(response.status_code, 404)
        self.create_handoff.assert_not_called()

    def test_registered_customer_handoff_success(self):
        customer = {
            "customer_id": "customer-test-001",
        }

        app.dependency_overrides[get_optional_current_customer] = lambda: customer

        self.get_session_customer_id.return_value = "customer-test-001"

        payload = {
            "session_id": "test-session-001",
            "message": "Please connect me to support.",
        }

        response = self.client.post(
            "/chat/handoff",
            json=payload,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["status"],
            "success",
        )

    def test_registered_customer_cannot_access_other_session(self):
        customer = {
            "customer_id": "customer-test-001",
        }

        app.dependency_overrides[get_optional_current_customer] = lambda: customer

        self.get_session_customer_id.return_value = "another-customer-001"

        payload = {
            "session_id": "test-session-001",
            "message": "I need support.",
        }

        response = self.client.post(
            "/chat/handoff",
            json=payload,
        )

        self.assertEqual(response.status_code, 403)
        self.create_handoff.assert_not_called()

    def test_duplicate_handoff_does_not_create_new_message(self):
        duplicate_result = {
            "conversation": {
                "conversation_id": "conversation-test-001",
                "session_id": "test-session-001",
                "status": "open",
                "priority": "normal",
            },
            "message": None,
            "created": False,
        }

        self.create_handoff.return_value = duplicate_result

        response = self.client.post(
            "/chat/handoff",
            json=self.guest_payload(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["created"])
        self.assertIsNone(response.json()["message"])

    def test_database_failure_returns_503(self):
        self.create_handoff.side_effect = sqlite3.OperationalError("Database is locked")

        response = self.client.post(
            "/chat/handoff",
            json=self.guest_payload(),
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Support service is temporarily unavailable.",
        )

    def test_empty_message_rejected(self):
        payload = self.guest_payload()
        payload["message"] = ""

        response = self.client.post(
            "/chat/handoff",
            json=payload,
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
