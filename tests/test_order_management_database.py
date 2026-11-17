import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.db import database


class TestOrderManagementDatabase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )
        self.db_patcher.start()

        database.init_db()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def create_test_customer(
        self,
        full_name="Test Customer",
        email="customer@example.com",
    ):
        database.create_customer(
            full_name,
            email,
            "test-password-hash",
        )

        customer = database.get_customer_by_email(email)
        return customer["customer_id"]

    def create_test_order(
        self,
        customer_id=None,
        customer_phone_last4="1234",
        total_amount_paisa=250000,
        product_name="Test Product",
    ):
        if customer_id is None:
            customer_id = self.create_test_customer()

        return database.create_order(
            customer_id=customer_id,
            customer_phone_last4=customer_phone_last4,
            total_amount_paisa=total_amount_paisa,
            delivery_address="Dhaka, Bangladesh",
            items=[
                {
                    "product_name": product_name,
                    "quantity": 2,
                    "unit_price_paisa": 125000,
                }
            ],
        )

    # --------------------------------------------------------
    # LIST ADMIN ORDERS
    # --------------------------------------------------------

    def test_list_admin_orders_empty_database(self):
        result = database.list_admin_orders()

        self.assertEqual(result["items"], [])
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["limit"], 50)
        self.assertEqual(result["offset"], 0)

    def test_list_admin_orders_returns_orders(self):
        customer_id = self.create_test_customer()

        self.create_test_order(customer_id)
        self.create_test_order(
            customer_id,
            product_name="Another Product",
        )

        result = database.list_admin_orders()

        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["items"]), 2)

    def test_list_admin_orders_includes_customer_information(self):
        customer_id = self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        self.create_test_order(customer_id)

        result = database.list_admin_orders()
        order = result["items"][0]

        self.assertEqual(order["customer_id"], customer_id)
        self.assertEqual(order["customer_name"], "Rahim Ahmed")
        self.assertEqual(order["customer_email"], "rahim@example.com")

    def test_list_admin_orders_pagination(self):
        customer_id = self.create_test_customer()

        self.create_test_order(customer_id, product_name="Product One")
        self.create_test_order(customer_id, product_name="Product Two")
        self.create_test_order(customer_id, product_name="Product Three")

        result = database.list_admin_orders(
            limit=2,
            offset=1,
        )

        self.assertEqual(result["total"], 3)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["limit"], 2)
        self.assertEqual(result["offset"], 1)

    # --------------------------------------------------------
    # SEARCH
    # --------------------------------------------------------

    def test_list_admin_orders_search_by_customer_name(self):
        rahim_id = self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        karim_id = self.create_test_customer(
            "Karim Ahmed",
            "karim@example.com",
        )

        self.create_test_order(rahim_id)
        self.create_test_order(karim_id)

        result = database.list_admin_orders(search="Rahim")

        self.assertEqual(result["total"], 1)
        self.assertEqual(
            result["items"][0]["customer_name"],
            "Rahim Ahmed",
        )

    def test_list_admin_orders_search_by_customer_email(self):
        rahim_id = self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        karim_id = self.create_test_customer(
            "Karim Ahmed",
            "karim@example.com",
        )

        self.create_test_order(rahim_id)
        self.create_test_order(karim_id)

        result = database.list_admin_orders(
            search="karim@example.com",
        )

        self.assertEqual(result["total"], 1)
        self.assertEqual(
            result["items"][0]["customer_email"],
            "karim@example.com",
        )

    def test_list_admin_orders_search_by_order_id(self):
        customer_id = self.create_test_customer()

        order_id = self.create_test_order(customer_id)
        self.create_test_order(customer_id)

        result = database.list_admin_orders(search=order_id)

        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["order_id"], order_id)

    def test_list_admin_orders_search_escapes_like_wildcards(self):
        customer_id = self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        self.create_test_order(customer_id)

        result = database.list_admin_orders(search="%")

        self.assertEqual(result["total"], 0)

    # --------------------------------------------------------
    # STATUS FILTER
    # --------------------------------------------------------

    def test_list_admin_orders_filters_by_status(self):
        customer_id = self.create_test_customer()

        pending_order_id = self.create_test_order(customer_id)
        confirmed_order_id = self.create_test_order(customer_id)

        database.update_order_status(
            confirmed_order_id,
            "confirmed",
        )

        result = database.list_admin_orders(status="pending")

        self.assertEqual(result["total"], 1)
        self.assertEqual(
            result["items"][0]["order_id"],
            pending_order_id,
        )

    def test_list_admin_orders_status_is_case_insensitive(self):
        customer_id = self.create_test_customer()
        order_id = self.create_test_order(customer_id)

        result = database.list_admin_orders(status="PENDING")

        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["order_id"], order_id)

    def test_list_admin_orders_combines_search_and_status(self):
        rahim_id = self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        karim_id = self.create_test_customer(
            "Karim Ahmed",
            "karim@example.com",
        )

        self.create_test_order(rahim_id)
        karim_order_id = self.create_test_order(karim_id)

        database.update_order_status(
            karim_order_id,
            "confirmed",
        )

        result = database.list_admin_orders(
            status="confirmed",
            search="Karim",
        )

        self.assertEqual(result["total"], 1)
        self.assertEqual(
            result["items"][0]["customer_name"],
            "Karim Ahmed",
        )

    # --------------------------------------------------------
    # DATA SECURITY
    # --------------------------------------------------------

    def test_list_admin_orders_excludes_sensitive_fields(self):
        customer_id = self.create_test_customer()
        self.create_test_order(customer_id)

        result = database.list_admin_orders()
        order = result["items"][0]

        self.assertNotIn("password_hash", order)
        self.assertNotIn("customer_phone_last4", order)
        self.assertNotIn("delivery_address", order)

        self.assertIn("order_id", order)
        self.assertIn("customer_id", order)
        self.assertIn("customer_name", order)
        self.assertIn("customer_email", order)
        self.assertIn("total_amount_paisa", order)
        self.assertIn("currency", order)
        self.assertIn("status", order)
        self.assertIn("created_at", order)
        self.assertIn("updated_at", order)

    # --------------------------------------------------------
    # INPUT VALIDATION
    # --------------------------------------------------------

    def test_list_admin_orders_invalid_inputs(self):
        invalid_cases = [
            {"limit": 0},
            {"limit": 101},
            {"limit": True},
            {"limit": "10"},
            {"offset": -1},
            {"offset": True},
            {"offset": "10"},
            {"status": "unknown"},
            {"status": 123},
            {"status": ""},
            {"search": 123},
            {"search": None, "limit": False},
            {"search": "x" * 201},
        ]

        for kwargs in invalid_cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    database.list_admin_orders(**kwargs)


    # --------------------------------------------------------
    # GET ADMIN ORDER DETAILS
    # --------------------------------------------------------

    def test_get_admin_order_details_returns_order(self):
        customer_id = self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        order_id = self.create_test_order(customer_id)

        result = database.get_admin_order_details(order_id)

        self.assertIsNotNone(result)
        self.assertEqual(result["order_id"], order_id)
        self.assertEqual(result["customer_id"], customer_id)
        self.assertEqual(result["customer_name"], "Rahim Ahmed")
        self.assertEqual(result["customer_email"], "rahim@example.com")
        self.assertEqual(result["total_amount_paisa"], 250000)
        self.assertEqual(result["status"], "pending")

    def test_get_admin_order_details_includes_delivery_address(self):
        customer_id = self.create_test_customer()
        order_id = self.create_test_order(customer_id)

        result = database.get_admin_order_details(order_id)

        self.assertEqual(
            result["delivery_address"],
            "Dhaka, Bangladesh",
        )

    def test_get_admin_order_details_includes_order_items(self):
        customer_id = self.create_test_customer()
        order_id = self.create_test_order(customer_id)

        result = database.get_admin_order_details(order_id)

        self.assertIn("items", result)
        self.assertEqual(len(result["items"]), 1)

        item = result["items"][0]

        self.assertEqual(item["product_name"], "Test Product")
        self.assertEqual(item["quantity"], 2)
        self.assertEqual(item["unit_price_paisa"], 125000)

    def test_get_admin_order_details_returns_multiple_items(self):
        customer_id = self.create_test_customer()

        order_id = database.create_order(
            customer_id=customer_id,
            customer_phone_last4="5678",
            total_amount_paisa=500000,
            delivery_address="Dhaka, Bangladesh",
            items=[
                {
                    "product_name": "Laptop",
                    "quantity": 1,
                    "unit_price_paisa": 400000,
                },
                {
                    "product_name": "Mouse",
                    "quantity": 2,
                    "unit_price_paisa": 50000,
                },
            ],
        )

        result = database.get_admin_order_details(order_id)

        self.assertIsNotNone(result)
        self.assertEqual(len(result["items"]), 2)

        product_names = [
            item["product_name"]
            for item in result["items"]
        ]

        self.assertEqual(
            product_names,
            ["Laptop", "Mouse"],
        )

    def test_get_admin_order_details_nonexistent_order_returns_none(self):
        result = database.get_admin_order_details(
            "nonexistent-order-id"
        )

        self.assertIsNone(result)

    def test_get_admin_order_details_rejects_invalid_order_id(self):
        invalid_order_ids = [
            "",
            "   ",
            None,
            123,
            True,
            [],
            {},
        ]

        for order_id in invalid_order_ids:
            with self.subTest(order_id=order_id):
                with self.assertRaises(ValueError):
                    database.get_admin_order_details(order_id)

    def test_get_admin_order_details_excludes_sensitive_fields(self):
        customer_id = self.create_test_customer()
        order_id = self.create_test_order(customer_id)

        result = database.get_admin_order_details(order_id)

        self.assertNotIn("password_hash", result)
        self.assertNotIn("customer_phone_last4", result)

        self.assertIn("delivery_address", result)
        self.assertIn("customer_name", result)
        self.assertIn("customer_email", result)

        for item in result["items"]:
            self.assertNotIn("password_hash", item)
            self.assertNotIn("customer_phone_last4", item)

            self.assertIn("product_name", item)
            self.assertIn("quantity", item)
            self.assertIn("unit_price_paisa", item)
if __name__ == "__main__":
    unittest.main()
