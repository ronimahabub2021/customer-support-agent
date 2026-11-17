import unittest

from tests.order_test_helpers import OrderAPITestBase


class TestOrdersAPI(OrderAPITestBase):

    def test_customer_can_list_own_orders(self):
        response = self.client.get(
            "/orders",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 2)

        returned_ids = {
            order["order_id"]
            for order in data["orders"]
        }

        self.assertIn(self.order_id, returned_ids)
        self.assertIn(self.second_order_id, returned_ids)
        self.assertNotIn(self.other_order_id, returned_ids)

    def test_order_list_does_not_expose_sensitive_data(self):
        response = self.client.get(
            "/orders",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 200)

        serialized = response.text.lower()

        self.assertNotIn("customer_phone_last4", serialized)
        self.assertNotIn("delivery_address", serialized)
        self.assertNotIn("customer_id", serialized)
        self.assertNotIn("1234", serialized)

    def test_order_list_requires_authentication(self):
        response = self.client.get("/orders")

        self.assertEqual(response.status_code, 401)

    def test_customer_can_verify_own_order(self):
        response = self.verify_order(
            self.order_id,
            phone_last4="1234",
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(data["verification_token"])
        self.assertEqual(data["token_type"], "bearer")
        self.assertEqual(data["expires_in"], 300)

    def test_wrong_phone_digits_are_rejected(self):
        response = self.verify_order(
            self.order_id,
            phone_last4="9999",
        )

        self.assertEqual(response.status_code, 404)

    def test_another_customer_cannot_verify_order(self):
        response = self.verify_order(
            self.order_id,
            headers=self.other_auth_headers,
            phone_last4="1234",
        )

        self.assertEqual(response.status_code, 404)

    def test_verification_requires_authentication(self):
        response = self.client.post(
            f"/orders/{self.order_id}/verify",
            json={"phone_last4": "1234"},
        )

        self.assertEqual(response.status_code, 401)

    def test_invalid_phone_format_is_rejected(self):
        invalid_values = [
            "123",
            "12345",
            "12a4",
            "১২৩৪",
            " 123",
        ]

        for value in invalid_values:
            with self.subTest(phone_last4=value):
                response = self.client.post(
                    f"/orders/{self.order_id}/verify",
                    headers=self.auth_headers,
                    json={"phone_last4": value},
                )

                self.assertEqual(response.status_code, 422)

    def test_order_details_require_verification_token(self):
        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_can_access_verified_order_details(self):
        verification = self.verify_order(
            self.order_id,
            phone_last4="1234",
        )

        self.assertEqual(verification.status_code, 200)

        verification_token = verification.json()["verification_token"]

        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers(verification_token),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["order_id"], self.order_id)
        self.assertEqual(data["delivery_address"], "House 10, Road 5, Dhaka")
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["items"][0]["product_name"], "Wireless Mouse")

    def test_order_details_do_not_expose_phone_digits(self):
        verification = self.verify_order(self.order_id)

        verification_token = verification.json()["verification_token"]

        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers(verification_token),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertNotIn("customer_phone_last4", data)
        self.assertNotIn("customer_id", data)
        self.assertNotIn("password_hash", data)

    def test_verification_token_cannot_access_another_order(self):
        verification = self.verify_order(self.order_id)

        verification_token = verification.json()["verification_token"]

        response = self.client.get(
            f"/orders/{self.second_order_id}",
            headers=self.detail_headers(verification_token),
        )

        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_access_another_customers_order_details(self):
        token = self.create_verification_token(
            customer_id=self.customer_id,
            order_id=self.other_order_id,
        )

        response = self.client.get(
            f"/orders/{self.other_order_id}",
            headers=self.detail_headers(token),
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_verification_token_is_rejected(self):
        response = self.client.get(
            f"/orders/{self.order_id}",
            headers=self.detail_headers("invalid.jwt.token"),
        )

        self.assertEqual(response.status_code, 401)

    def test_order_list_limit_validation(self):
        response = self.client.get(
            "/orders?limit=101",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
