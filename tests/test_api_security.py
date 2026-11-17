import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app


class TestAPISecurity(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

        # Mock business knowledge
        self.p_knowledge = patch(
            "app.api.chat.load_business_knowledge",
            return_value="ShopBD demo knowledge",
        )

        # Mock AI response
        self.p_generate = patch(
            "app.api.chat.generate_response",
            return_value="Hello! How can I help you?",
        )

        # Mock session creation
        self.p_create = patch(
            "app.api.chat.create_session",
            return_value="test-session-001",
        )

        # Mock session existence
        self.p_exists = patch(
            "app.api.chat.session_exists",
            return_value=True,
        )

        # Mock guest session token verification
        self.p_verify = patch(
            "app.api.chat.verify_session_token",
            return_value=True,
        )

        # Mock session owner lookup
        self.p_owner = patch(
            "app.api.chat.get_session_customer_id",
            return_value=None,
        )

        # Mock conversation history
        self.p_history = patch(
            "app.api.chat.get_recent_messages",
            return_value=[],
        )

        # Mock message saving
        self.p_save = patch(
            "app.api.chat.save_exchange",
        )

        # Start all mocks
        self.mock_knowledge = self.p_knowledge.start()
        self.mock_generate = self.p_generate.start()
        self.mock_create = self.p_create.start()
        self.mock_exists = self.p_exists.start()
        self.mock_verify = self.p_verify.start()
        self.mock_owner = self.p_owner.start()
        self.mock_history = self.p_history.start()
        self.mock_save = self.p_save.start()

        # Cleanup
        self.addCleanup(self.p_knowledge.stop)
        self.addCleanup(self.p_generate.stop)
        self.addCleanup(self.p_create.stop)
        self.addCleanup(self.p_exists.stop)
        self.addCleanup(self.p_verify.stop)
        self.addCleanup(self.p_owner.stop)
        self.addCleanup(self.p_history.stop)
        self.addCleanup(self.p_save.stop)

    # Helper: Send request as an authenticated customer
    def _post_as_customer(
        self,
        customer_id,
        payload,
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
            return self.client.post(
                "/chat",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
            )

    # ==================================================
    # EXISTING GUEST SESSION SECURITY TESTS
    # ==================================================

    # 1. New guest session must return a session token
    def test_new_session_returns_token(self):

        response = self.client.post(
            "/chat",
            json={"message": "Hello"},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "success")
        self.assertEqual(
            data["session_id"],
            "test-session-001",
        )

        self.assertIsInstance(
            data["session_token"],
            str,
        )

        self.assertGreater(
            len(data["session_token"]),
            0,
        )

        self.mock_create.assert_called_once()

        created_token = self.mock_create.call_args.kwargs["session_token"]

        self.assertEqual(
            data["session_token"],
            created_token,
        )

        self.assertNotIn(
            "customer_id",
            self.mock_create.call_args.kwargs,
        )

    # 2. Correct guest token must be accepted
    def test_correct_token_is_accepted(self):

        response = self.client.post(
            "/chat",
            json={
                "message": "Hello again",
                "session_id": "test-session-001",
                "session_token": "correct-secret-token",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.mock_verify.assert_called_once_with(
            "test-session-001",
            "correct-secret-token",
        )

        self.assertIsNone(response.json()["session_token"])

    # 3. Missing guest token must return 403
    def test_missing_token_returns_403(self):

        response = self.client.post(
            "/chat",
            json={
                "message": "Hello",
                "session_id": "test-session-001",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.mock_verify.assert_not_called()

    # 4. Wrong guest token must return 403
    def test_wrong_token_returns_403(self):

        self.mock_verify.return_value = False

        response = self.client.post(
            "/chat",
            json={
                "message": "Hello",
                "session_id": "test-session-001",
                "session_token": "wrong-secret-token",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.mock_verify.assert_called_once_with(
            "test-session-001",
            "wrong-secret-token",
        )

    # 5. Unknown session must return 404
    def test_unknown_session_returns_404(self):

        self.mock_exists.return_value = False

        response = self.client.post(
            "/chat",
            json={
                "message": "Hello",
                "session_id": "00000000-0000-4000-8000-000000000000",
                "session_token": "some-token",
            },
        )

        self.assertEqual(response.status_code, 404)

        self.mock_verify.assert_not_called()

        self.mock_owner.assert_not_called()

    # ==================================================
    # REGISTERED CUSTOMER SESSION SECURITY TESTS
    # ==================================================

    # 6. Registered customer creates an owned session
    def test_registered_customer_creates_owned_session(self):

        response = self._post_as_customer(
            "customer-A",
            {
                "message": "Hello",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "success")

        self.assertEqual(
            data["session_id"],
            "test-session-001",
        )

        # Registered customer must not receive guest token
        self.assertIsNone(data["session_token"])

        self.mock_create.assert_called_once()

        create_kwargs = self.mock_create.call_args.kwargs

        self.assertEqual(
            create_kwargs["customer_id"],
            "customer-A",
        )

        self.assertTrue(create_kwargs["session_token"])

        self.assertNotEqual(
            data["session_token"],
            create_kwargs["session_token"],
        )

    # 7. Registered customer can access own session
    def test_customer_can_access_own_session(self):

        self.mock_owner.return_value = "customer-A"

        response = self._post_as_customer(
            "customer-A",
            {
                "message": "Continue my conversation",
                "session_id": "test-session-001",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsNone(response.json()["session_token"])

        self.mock_verify.assert_not_called()

        self.mock_save.assert_called_once()

    # 8. Customer A cannot access Customer B session
    def test_customer_cannot_access_another_customer_session(self):

        self.mock_owner.return_value = "customer-B"

        response = self._post_as_customer(
            "customer-A",
            {
                "message": "Access another customer's session",
                "session_id": "test-session-001",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.mock_save.assert_not_called()

        self.mock_generate.assert_not_called()

    # 9. Guest cannot access registered customer session
    def test_guest_cannot_access_registered_session(self):

        self.mock_owner.return_value = "customer-A"

        response = self.client.post(
            "/chat",
            json={
                "message": "Hello",
                "session_id": "test-session-001",
                "session_token": "guest-token",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.mock_verify.assert_not_called()

        self.mock_save.assert_not_called()

    # 10. Invalid JWT must not fall back to guest
    def test_invalid_jwt_does_not_fall_back_to_guest(self):

        with patch(
            "app.api.dependencies.decode_access_token",
            side_effect=ValueError("Invalid token"),
        ):
            response = self.client.post(
                "/chat",
                json={
                    "message": "Hello",
                },
                headers={"Authorization": "Bearer invalid-token"},
            )

        self.assertEqual(response.status_code, 401)

        self.mock_create.assert_not_called()

    # 11. Expired JWT must not fall back to guest
    def test_expired_jwt_does_not_fall_back_to_guest(self):

        with patch(
            "app.api.dependencies.decode_access_token",
            side_effect=ValueError("Token expired"),
        ):
            response = self.client.post(
                "/chat",
                json={
                    "message": "Hello",
                },
                headers={"Authorization": "Bearer expired-token"},
            )

        self.assertEqual(response.status_code, 401)

        self.mock_create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
