
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.db import database


class TestDashboardDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "dashboard_test.db"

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

    def create_customer(
        self,
        name="Test Customer",
        email="customer@example.com",
    ):
        return database.create_customer(
            full_name=name,
            email=email,
            password_hash="test-password-hash",
        )

    def create_admin(
        self,
        name="Test Admin",
        email="admin@example.com",
        role="super_admin",
    ):
        return database.create_admin(
            full_name=name,
            email=email,
            password_hash="test-password-hash",
            role=role,
        )

    def create_order(
        self,
        customer_id,
        amount=100000,
        currency="BDT",
        status="pending",
    ):
        # create_order() supports pending status by default.
        # Other statuses are set directly in the isolated test DB.

        order_id = database.create_order(
            customer_id=customer_id,
            customer_phone_last4="1234",
            total_amount_paisa=amount,
            currency=currency,
            delivery_address="Private Test Address",
            items=[
                {
                    "product_name": "Test Product",
                    "quantity": 1,
                    "unit_price_paisa": amount,
                }
            ],
        )

        if status != "pending":
            with database.get_db_connection() as connection:
                connection.execute(
                    """
                    UPDATE orders
                    SET status = ?
                    WHERE order_id = ?
                    """,
                    (status, order_id),
                )

        return order_id

    # --------------------------------------------------
    # EMPTY DATABASE
    # --------------------------------------------------

    def test_empty_database_returns_zero_statistics(self):
        result = database.get_dashboard_summary()

        self.assertEqual(result["customers"]["total"], 0)
        self.assertEqual(result["customers"]["active"], 0)
        self.assertEqual(result["admins"]["active"], 0)
        self.assertEqual(result["orders"]["total"], 0)

        self.assertEqual(
            result["orders"]["by_status"],
            {},
        )

        self.assertEqual(
            result["orders"]["total_order_value"],
            [],
        )

        self.assertEqual(result["recent_orders"], [])
        self.assertEqual(result["recent_activities"], [])

    # --------------------------------------------------
    # CUSTOMER STATISTICS
    # --------------------------------------------------

    def test_customer_statistics_are_correct(self):
        first_id = self.create_customer()

        self.create_customer(
            name="Second Customer",
            email="second@example.com",
        )

        # update_customer() does not exist.
        # Update the isolated test database directly.
        with database.get_db_connection() as connection:
            connection.execute(
                """
                UPDATE customers
                SET is_active = 0
                WHERE customer_id = ?
                """,
                (first_id,),
            )

        result = database.get_dashboard_summary()

        self.assertEqual(result["customers"]["total"], 2)
        self.assertEqual(result["customers"]["active"], 1)

    # --------------------------------------------------
    # ADMIN STATISTICS
    # --------------------------------------------------

    def test_active_admin_count_is_correct(self):
        first_admin = self.create_admin()

        # Create a second active super admin so that
        # the last-super-admin protection is preserved.
        self.create_admin(
            name="Second Super Admin",
            email="second-admin@example.com",
            role="super_admin",
        )

        self.create_admin(
            name="Support Admin",
            email="support@example.com",
            role="support",
        )

        database.deactivate_admin(first_admin)

        result = database.get_dashboard_summary()

        self.assertEqual(result["admins"]["active"], 2)

    # --------------------------------------------------
    # ORDER STATISTICS
    # --------------------------------------------------

    def test_order_count_and_status_breakdown(self):
        customer_id = self.create_customer()

        self.create_order(
            customer_id,
            status="pending",
        )

        self.create_order(
            customer_id,
            amount=200000,
            status="confirmed",
        )

        self.create_order(
            customer_id,
            amount=300000,
            status="cancelled",
        )

        result = database.get_dashboard_summary()

        self.assertEqual(result["orders"]["total"], 3)

        self.assertEqual(
            result["orders"]["by_status"],
            {
                "cancelled": 1,
                "confirmed": 1,
                "pending": 1,
            },
        )

    def test_order_value_is_grouped_by_currency(self):
        customer_id = self.create_customer()

        self.create_order(
            customer_id,
            amount=100000,
            currency="BDT",
        )

        self.create_order(
            customer_id,
            amount=200000,
            currency="BDT",
        )

        self.create_order(
            customer_id,
            amount=50000,
            currency="USD",
        )

        result = database.get_dashboard_summary()

        self.assertEqual(
            result["orders"]["total_order_value"],
            [
                {
                    "currency": "BDT",
                    "total_amount_paisa": 300000,
                },
                {
                    "currency": "USD",
                    "total_amount_paisa": 50000,
                },
            ],
        )

    def test_cancelled_order_value_is_excluded(self):
        customer_id = self.create_customer()

        self.create_order(
            customer_id,
            amount=100000,
            status="cancelled",
        )

        result = database.get_dashboard_summary()

        self.assertEqual(
            result["orders"]["total_order_value"],
            [],
        )

    # --------------------------------------------------
    # RECENT ORDERS
    # --------------------------------------------------

    def test_recent_orders_contain_safe_fields_only(self):
        customer_id = self.create_customer()

        self.create_order(customer_id)

        result = database.get_dashboard_summary()

        self.assertEqual(len(result["recent_orders"]), 1)

        order = result["recent_orders"][0]

        self.assertEqual(
            order["customer_name"],
            "Test Customer",
        )

        self.assertNotIn("customer_id", order)
        self.assertNotIn("delivery_address", order)
        self.assertNotIn("customer_phone_last4", order)

    def test_recent_order_limit_is_respected(self):
        customer_id = self.create_customer()

        for index in range(7):
            self.create_order(
                customer_id,
                amount=100000 + index,
            )

        result = database.get_dashboard_summary(
            recent_limit=3,
        )

        self.assertEqual(len(result["recent_orders"]), 3)

    # --------------------------------------------------
    # RECENT ADMIN ACTIVITIES
    # --------------------------------------------------

    def test_recent_activities_exclude_sensitive_fields(self):
        admin_id = self.create_admin()

        database.create_audit_log(
            admin_id=admin_id,
            action="admin_created",
            entity_type="admin",
            entity_id="test-entity",
            details={"email": "private@example.com"},
            ip_address="192.168.1.10",
        )

        result = database.get_dashboard_summary()

        self.assertEqual(
            len(result["recent_activities"]),
            1,
        )

        activity = result["recent_activities"][0]

        self.assertEqual(
            activity["admin_name"],
            "Test Admin",
        )

        self.assertNotIn("ip_address", activity)
        self.assertNotIn("details", activity)
        self.assertNotIn("entity_id", activity)
        self.assertNotIn("admin_id", activity)

    # --------------------------------------------------
    # INPUT VALIDATION
    # --------------------------------------------------

    def test_invalid_recent_limit_is_rejected(self):
        invalid_limits = [
            0,
            -1,
            21,
            True,
            False,
            1.5,
            "5",
            None,
        ]

        for limit in invalid_limits:
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    database.get_dashboard_summary(
                        recent_limit=limit,
                    )


if __name__ == "__main__":
    unittest.main()
