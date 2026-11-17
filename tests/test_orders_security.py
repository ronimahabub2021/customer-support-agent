import unittest
from datetime import timedelta

from tests.order_test_helpers import OrderAPITestBase


class TestOrdersSecurity(OrderAPITestBase):

    def test_expired_customer_jwt_is_rejected(self):
        expired_token = self.create_verification_token(
            purpose="customer_access",
            expires_delta=timedelta(seconds=-10),
        )

        response = self.client.get(
            "/orders",
            headers={
                "Authorization": f"Bearer {expired_token}",
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_expired_order_verification_token_is_rejected(self):
        expired_token = self.create_verification_token(
            expires_delta=timedelta(seconds=-10),
        )

        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers(expired_token),
        )

        self.assertEqual(response.status_code, 401)

    def test_wrong_token_purpose_is_rejected(self):
        wrong_purpose_token = self.create_verification_token(
            purpose="customer_access",
        )

        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers(wrong_purpose_token),
        )

        self.assertEqual(response.status_code, 403)

    def test_verification_token_for_another_customer_is_rejected(self):
        token = self.create_verification_token(
            customer_id=self.other_customer_id,
            order_id=self.order_id,
        )

        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers(token),
        )

        self.assertEqual(response.status_code, 403)

    def test_wrong_order_id_in_verification_token_is_rejected(self):
        token = self.create_verification_token(
            order_id=self.second_order_id,
        )

        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers(token),
        )

        self.assertEqual(response.status_code, 403)

    def test_order_verification_token_cannot_replace_customer_jwt(self):
        verification = self.verify_order(self.order_id)

        verification_token = verification.json()["verification_token"]

        response = self.client.get(
            f"/orders/{self.order_id}",
            headers={
                "Authorization": f"Bearer {verification_token}",
                "X-Order-Verification-Token": verification_token,
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_nonexistent_order_returns_404(self):
        nonexistent_order_id = "00000000-0000-4000-8000-000000000000"

        token = self.create_verification_token(
            order_id=nonexistent_order_id,
        )

        response = self.client.get(
            f"/orders/{nonexistent_order_id}",
            headers=self.detail_headers(token),
        )

        self.assertEqual(response.status_code, 404)

    def test_order_verification_token_is_order_scoped(self):
        first_verification = self.verify_order(self.order_id)

        self.assertEqual(first_verification.status_code, 200)

        token = first_verification.json()["verification_token"]

        first_response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers(token),
        )

        second_response = self.client.get(
            f"/orders/{self.second_order_id}",
            headers=self.detail_headers(token),
        )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 403)

    def test_customer_cannot_change_order_status_through_customer_api(self):
        response = self.client.patch(
            f"/orders/{self.order_id}",
            headers=self.auth_headers,
            json={"status": "delivered"},
        )

        self.assertEqual(response.status_code, 405)

        order = __import__(
            "app.db.database",
            fromlist=["get_order_by_id"],
        ).get_order_by_id(self.order_id)

        self.assertEqual(order["status"], "pending")

    def test_verification_response_does_not_expose_phone_digits(self):
        response = self.verify_order(self.order_id)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertNotIn("phone_last4", data)
        self.assertNotIn("customer_phone_last4", data)
        self.assertNotIn("customer_id", data)

    def test_invalid_authorization_scheme_is_rejected(self):
        response = self.client.get(
            "/orders",
            headers={"Authorization": "Basic abc123"},
        )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
