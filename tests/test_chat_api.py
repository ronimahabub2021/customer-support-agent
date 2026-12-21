import sqlite3
import unittest
import tempfile
from pathlib import Path
from app.db import database
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class TestChatAPI(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.db_patcher = patch.object(database, "DB_PATH", self.db_path)
        self.db_patcher.start()
        database.init_db()
        self.client = TestClient(app)

def tearDown(self):
    self.db_patcher.stop()
    self.temp_dir.cleanup()
    

    @patch("app.api.chat.generate_response")
    @patch("app.api.chat.load_business_knowledge")
    def test_chat_success(self, mock_knowledge, mock_generate):
        mock_knowledge.return_value = "ShopBD demo business policy"
        mock_generate.return_value = "ঢাকার মধ্যে Demo Delivery Charge 60 BDT."

        response = self.client.post(
            "/chat",
            json={"message": "ঢাকার delivery charge কত?"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")
        self.assertIn("Delivery Charge", response.json()["reply"])

    def test_empty_message_rejected(self):
        response = self.client.post(
            "/chat",
            json={"message": ""},
        )

        self.assertEqual(response.status_code, 422)

    def test_missing_message_rejected(self):
        response = self.client.post(
            "/chat",
            json={},
        )

        self.assertEqual(response.status_code, 422)

    def test_long_message_rejected(self):
        response = self.client.post(
            "/chat",
            json={"message": "A" * 4001},
        )

        self.assertEqual(response.status_code, 422)

    def test_unknown_session_returns_404(self):
        response = self.client.post(
            "/chat",
            json={
                "message": "Hello",
                "session_id": "00000000-0000-4000-8000-000000000000",
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json()["detail"],
            "Chat session not found.",
        )

    @patch("app.api.chat.load_business_knowledge")
    def test_knowledge_error(self, mock_knowledge):
        mock_knowledge.side_effect = FileNotFoundError("Knowledge file missing")

        response = self.client.post(
            "/chat",
            json={"message": "Hello"},
        )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.json()["detail"],
            "Business knowledge is not available.",
        )

    @patch("app.api.chat.generate_response")
    @patch("app.api.chat.load_business_knowledge")
    def test_gemini_failure(self, mock_knowledge, mock_generate):
        mock_knowledge.return_value = "ShopBD demo knowledge"
        mock_generate.side_effect = RuntimeError("Gemini unavailable")

        response = self.client.post(
            "/chat",
            json={"message": "Hello"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "AI support is temporarily unavailable. Please try again later.",
        )

    # Database Failure Tests

    @patch("app.api.chat.get_recent_messages")
    @patch("app.api.chat.create_session")
    @patch("app.api.chat.load_business_knowledge")
    def test_database_session_retrieval_failure(
        self,
        mock_knowledge,
        mock_create_session,
        mock_history,
    ):
        mock_knowledge.return_value = "ShopBD demo knowledge"
        mock_create_session.return_value = "test-session-001"

        mock_history.side_effect = sqlite3.OperationalError("Database is locked")

        response = self.client.post(
            "/chat",
            json={"message": "Hello"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Chat service is temporarily unavailable.",
        )

    @patch("app.api.chat.save_message")
    @patch("app.api.chat.get_recent_messages")
    @patch("app.api.chat.create_session")
    @patch("app.api.chat.load_business_knowledge")
    def test_database_customer_message_save_failure(
        self,
        mock_knowledge,
        mock_create_session,
        mock_history,
        mock_save,
    ):
        mock_knowledge.return_value = "ShopBD demo knowledge"
        mock_create_session.return_value = "test-session-002"
        mock_history.return_value = []

        mock_save.side_effect = sqlite3.OperationalError("Database disk error")

        response = self.client.post(
            "/chat",
            json={"message": "Hello"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Chat service is temporarily unavailable.",
        )

    @patch("app.api.chat.save_exchange")
    @patch("app.api.chat.generate_response")
    @patch("app.api.chat.get_recent_messages")
    @patch("app.api.chat.create_session")
    @patch("app.api.chat.load_business_knowledge")
    def test_database_customer_message_save_failure(
        self,
        mock_knowledge,
        mock_create_session,
        mock_history,
        mock_generate,
        mock_save_exchange,
    ):
        mock_knowledge.return_value = "ShopBD demo knowledge"
        mock_create_session.return_value = "test-session-002"
        mock_history.return_value = []
        mock_generate.return_value = "Hello!"

        mock_save_exchange.side_effect = sqlite3.OperationalError("Database disk error")

        response = self.client.post(
            "/chat",
            json={"message": "Hello"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Chat service is temporarily unavailable.",
        )

    @patch("app.api.chat.save_exchange")
    @patch("app.api.chat.generate_response")
    @patch("app.api.chat.get_recent_messages")
    @patch("app.api.chat.create_session")
    @patch("app.api.chat.load_business_knowledge")
    def test_database_ai_response_save_failure(
        self,
        mock_knowledge,
        mock_create_session,
        mock_history,
        mock_generate,
        mock_save_exchange,
    ):
        mock_knowledge.return_value = "ShopBD demo knowledge"
        mock_create_session.return_value = "test-session-003"
        mock_history.return_value = []

        mock_generate.return_value = "Hello! How can I help you?"

        mock_save_exchange.side_effect = sqlite3.OperationalError(
            "Database write failed"
        )

        response = self.client.post(
            "/chat",
            json={"message": "Hello"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Chat service is temporarily unavailable.",
        )


if __name__ == "__main__":
    unittest.main()
