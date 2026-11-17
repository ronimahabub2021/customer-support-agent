import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.db import database


class TestOrderDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "orders_test.db"

        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            self.db_path,
        )
        self.db_patcher.start()

        database.init_db()

        self.customer_id = database.create_customer(
            full_name="Test Customer",
            email="customer@example.com",
            password_hash="test-password-hash",
        )

        self.other_customer_id = database.create_customer(
            full_name="Other Customer",
            email="other@example.com",
            password_hash="other-password-hash",
        )

        self.phone_last4 = "1234"

        self.items = [
            {
                "product_name": "Wireless Mouse",
                "quantity": 2,
                "unit_price_paisa": 50000,
            },
            {
                "product_name": "Keyboard",
                "quantity": 1,
                "unit_price_paisa": 120000,
            },
        ]

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def create_test_order(self, **overrides):
        data = {
            "customer_id": self.customer_id,
            "customer_phone_last4": self.phone_last4,
            "total_amount_paisa": 220000,
            "delivery_address": "Dhaka, Bangladesh",
            "items": self.items,
        }
        data.update(overrides)

        return database.create_order(**data)

    # --------------------------------------------------
    # ORDER CREATION
    # --------------------------------------------------

    def test_create_order_successfully(self):
        order_id = self.create_test_order()

        self.assertIsInstance(order_id, str)
        self.assertTrue(order_id)

    def test_created_order_contains_correct_data(self):
        order_id = self.create_test_order()

        order = database.get_order_by_id(order_id)

        self.assertIsNotNone(order)
        self.assertEqual(order["order_id"], order_id)
        self.assertEqual(order["customer_id"], self.customer_id)
        self.assertEqual(order["customer_phone_last4"], "1234")
        self.assertEqual(order["total_amount_paisa"], 220000)
        self.assertEqual(order["currency"], "BDT")
        self.assertEqual(order["status"], "pending")
        self.assertEqual(
            order["delivery_address"],
            "Dhaka, Bangladesh",
        )

        self.assertEqual(len(order["items"]), 2)
        self.assertEqual(
            order["items"][0]["product_name"],
            "Wireless Mouse",
        )

    def test_get_nonexistent_order_returns_none(self):
        result = database.get_order_by_id("nonexistent-order")

        self.assertIsNone(result)

    def test_get_customer_orders_returns_only_own_orders(self):
        own_order_id = self.create_test_order()

        database.create_order(
            customer_id=self.other_customer_id,
            customer_phone_last4="5678",
            total_amount_paisa=100000,
            delivery_address="Chattogram, Bangladesh",
            items=[
                {
                    "product_name": "Headphone",
                    "quantity": 1,
                    "unit_price_paisa": 100000,
                }
            ],
        )

        orders = database.get_customer_orders(self.customer_id)

        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["order_id"], own_order_id)
        self.assertEqual(
            orders[0]["customer_id"],
            self.customer_id,
        )

    # --------------------------------------------------
    # ORDER OWNERSHIP / PHONE VERIFICATION
    # --------------------------------------------------

    def test_correct_customer_and_phone_can_verify_order(self):
        order_id = self.create_test_order()

        result = database.verify_order_ownership(
            order_id=order_id,
            customer_id=self.customer_id,
            customer_phone_last4="1234",
        )

        self.assertTrue(result)

    def test_another_customer_cannot_verify_order(self):
        order_id = self.create_test_order()

        result = database.verify_order_ownership(
            order_id=order_id,
            customer_id=self.other_customer_id,
            customer_phone_last4="1234",
        )

        self.assertFalse(result)

    def test_wrong_phone_digits_cannot_verify_order(self):
        order_id = self.create_test_order()

        result = database.verify_order_ownership(
            order_id=order_id,
            customer_id=self.customer_id,
            customer_phone_last4="9999",
        )

        self.assertFalse(result)

    # --------------------------------------------------
    # ORDER STATUS
    # --------------------------------------------------

    def test_valid_order_status_transition(self):
        order_id = self.create_test_order()

        result = database.update_order_status(
            order_id,
            "confirmed",
        )

        self.assertTrue(result)

        order = database.get_order_by_id(order_id)

        self.assertEqual(order["status"], "confirmed")

    def test_multiple_valid_status_transitions(self):
        order_id = self.create_test_order()

        valid_statuses = [
            "confirmed",
            "processing",
            "shipped",
            "delivered",
        ]

        for status in valid_statuses:
            with self.subTest(status=status):
                result = database.update_order_status(
                    order_id,
                    status,
                )

                self.assertTrue(result)

                order = database.get_order_by_id(order_id)
                self.assertEqual(order["status"], status)

    def test_invalid_status_transition_is_rejected(self):
        order_id = self.create_test_order()

        with self.assertRaises(ValueError):
            database.update_order_status(
                order_id,
                "delivered",
            )

        order = database.get_order_by_id(order_id)
        self.assertEqual(order["status"], "pending")

    def test_cancelled_order_cannot_be_reopened(self):
        order_id = self.create_test_order()

        database.update_order_status(
            order_id,
            "cancelled",
        )

        with self.assertRaises(ValueError):
            database.update_order_status(
                order_id,
                "confirmed",
            )

    def test_same_status_is_allowed(self):
        order_id = self.create_test_order()

        result = database.update_order_status(
            order_id,
            "pending",
        )

        self.assertTrue(result)

    def test_updating_nonexistent_order_returns_false(self):
        result = database.update_order_status(
            "missing-order",
            "confirmed",
        )

        self.assertFalse(result)

    # --------------------------------------------------
    # INPUT VALIDATION
    # --------------------------------------------------

    def test_invalid_phone_digits_are_rejected(self):
        with self.assertRaises(ValueError):
            self.create_test_order(
                customer_phone_last4="12AB",
            )

    def test_invalid_total_amount_is_rejected(self):
        with self.assertRaises(ValueError):
            self.create_test_order(
                total_amount_paisa=-100,
            )

    def test_empty_delivery_address_is_rejected(self):
        with self.assertRaises(ValueError):
            self.create_test_order(
                delivery_address="",
            )

    def test_empty_order_items_are_rejected(self):
        with self.assertRaises(ValueError):
            self.create_test_order(
                items=[],
            )

    def test_invalid_item_quantity_is_rejected(self):
        with self.assertRaises(ValueError):
            self.create_test_order(
                items=[
                    {
                        "product_name": "Mouse",
                        "quantity": 0,
                        "unit_price_paisa": 50000,
                    }
                ],
            )

    def test_negative_item_price_is_rejected(self):
        with self.assertRaises(ValueError):
            self.create_test_order(
                items=[
                    {
                        "product_name": "Mouse",
                        "quantity": 1,
                        "unit_price_paisa": -100,
                    }
                ],
            )

    # --------------------------------------------------
    # TRANSACTION ROLLBACK
    # --------------------------------------------------

    def test_order_creation_rolls_back_if_item_insert_fails(self):

        with database.get_db_connection() as connection:
            connection.execute(
                """
                CREATE TRIGGER fail_order_item_insert
                BEFORE INSERT ON order_items
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Simulated item insert failure'
                    );
                END;
                """
            )

        with self.assertRaises(sqlite3.IntegrityError):
            self.create_test_order()

        with database.get_db_connection() as connection:
            order_count = connection.execute(
                "SELECT COUNT(*) FROM orders"
            ).fetchone()[0]

            item_count = connection.execute(
                "SELECT COUNT(*) FROM order_items"
            ).fetchone()[0]

        self.assertEqual(order_count, 0)
        self.assertEqual(item_count, 0)


if __name__ == "__main__":
    unittest.main()
