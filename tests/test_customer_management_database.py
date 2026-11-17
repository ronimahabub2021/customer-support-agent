import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.db import database


class TestCustomerManagementDatabase(unittest.TestCase):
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

    # --------------------------------------------------------
    # LIST CUSTOMERS
    # --------------------------------------------------------

    def test_list_customers_empty_database(self):
        result = database.list_customers()

        self.assertEqual(result["items"], [])
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["limit"], 50)
        self.assertEqual(result["offset"], 0)

    def test_list_customers_returns_customers(self):
        self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        self.create_test_customer(
            "Karim Ahmed",
            "karim@example.com",
        )

        result = database.list_customers()

        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["items"]), 2)

    def test_list_customers_pagination(self):
        self.create_test_customer("Customer One", "one@example.com")
        self.create_test_customer("Customer Two", "two@example.com")
        self.create_test_customer("Customer Three", "three@example.com")

        result = database.list_customers(
            limit=2,
            offset=1,
        )

        self.assertEqual(result["total"], 3)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["limit"], 2)
        self.assertEqual(result["offset"], 1)

    def test_list_customers_search_by_name(self):
        self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        self.create_test_customer(
            "Karim Ahmed",
            "karim@example.com",
        )

        result = database.list_customers(search="Rahim")

        self.assertEqual(result["total"], 1)
        self.assertEqual(
            result["items"][0]["full_name"],
            "Rahim Ahmed",
        )

    def test_list_customers_search_by_email(self):
        self.create_test_customer(
            "Rahim Ahmed",
            "rahim@example.com",
        )
        self.create_test_customer(
            "Karim Ahmed",
            "karim@example.com",
        )

        result = database.list_customers(
            search="karim@example.com",
        )

        self.assertEqual(result["total"], 1)
        self.assertEqual(
            result["items"][0]["email"],
            "karim@example.com",
        )

    def test_list_customers_excludes_password_hash(self):
        self.create_test_customer()

        result = database.list_customers()

        customer = result["items"][0]

        self.assertNotIn("password_hash", customer)
        self.assertIn("customer_id", customer)
        self.assertIn("full_name", customer)
        self.assertIn("email", customer)
        self.assertIn("is_active", customer)

    # --------------------------------------------------------
    # CUSTOMER DETAILS
    # --------------------------------------------------------

    def test_get_customer_details(self):
        customer_id = self.create_test_customer()

        result = database.get_customer_details(customer_id)

        self.assertIsNotNone(result)
        self.assertEqual(result["customer_id"], customer_id)
        self.assertEqual(result["email"], "customer@example.com")
        self.assertNotIn("password_hash", result)

    def test_get_customer_details_unknown_customer(self):
        result = database.get_customer_details("unknown-customer-id")

        self.assertIsNone(result)

    # --------------------------------------------------------
    # CUSTOMER STATUS
    # --------------------------------------------------------

    def test_update_customer_status_deactivates_customer(self):
        customer_id = self.create_test_customer()

        result = database.update_customer_status(
            customer_id,
            False,
        )

        self.assertIsNotNone(result)
        self.assertFalse(result["is_active"])
        self.assertNotIn("password_hash", result)

    def test_update_customer_status_activates_customer(self):
        customer_id = self.create_test_customer()

        database.update_customer_status(customer_id, False)

        result = database.update_customer_status(
            customer_id,
            True,
        )

        self.assertIsNotNone(result)
        self.assertTrue(result["is_active"])

    def test_update_customer_status_unknown_customer(self):
        result = database.update_customer_status(
            "unknown-customer-id",
            False,
        )

        self.assertIsNone(result)

    # --------------------------------------------------------
    # CUSTOMER COUNTS
    # --------------------------------------------------------

    def test_count_customers(self):
        self.create_test_customer("Customer One", "one@example.com")
        self.create_test_customer("Customer Two", "two@example.com")

        self.assertEqual(database.count_customers(), 2)

    def test_count_active_and_inactive_customers(self):
        customer_one = self.create_test_customer(
            "Customer One",
            "one@example.com",
        )
        self.create_test_customer(
            "Customer Two",
            "two@example.com",
        )

        database.update_customer_status(customer_one, False)

        self.assertEqual(database.count_customers(is_active=True), 1)
        self.assertEqual(database.count_customers(is_active=False), 1)

    # --------------------------------------------------------
    # INPUT VALIDATION
    # --------------------------------------------------------

    def test_list_customers_invalid_inputs(self):
        invalid_cases = [
            {"limit": 0},
            {"limit": 101},
            {"limit": True},
            {"offset": -1},
            {"offset": True},
            {"is_active": 1},
            {"search": 123},
        ]

        for kwargs in invalid_cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                database.list_customers(**kwargs)

    def test_get_customer_details_invalid_id(self):
        invalid_ids = ["", "   ", None, 123]

        for customer_id in invalid_ids:
            with self.subTest(customer_id=customer_id):
                with self.assertRaises(ValueError):
                    database.get_customer_details(customer_id)

    def test_update_customer_status_invalid_inputs(self):
        with self.assertRaises(ValueError):
            database.update_customer_status("", False)

        with self.assertRaises(ValueError):
            database.update_customer_status(
                "some-customer-id",
                1,
            )

    def test_count_customers_invalid_status(self):
        with self.assertRaises(ValueError):
            database.count_customers(is_active=1)


if __name__ == "__main__":
    unittest.main()
