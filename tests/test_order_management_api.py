import sqlite3
import unittest
from unittest.mock import patch

from app.core.security import (
    create_admin_access_token,
    hash_password,
)
from app.db import database
from tests.order_test_helpers import OrderAPITestBase


class TestAdminOrderManagementAPI(OrderAPITestBase):
    def setUp(self):
        super().setUp()

        self.super_admin_id = database.create_admin(
            full_name="Super Admin",
            email="super@shopbd.com",
            password_hash=hash_password("StrongSuperPass123!"),
            role="super_admin",
        )

        self.admin_id = database.create_admin(
            full_name="Normal Admin",
            email="admin@shopbd.com",
            password_hash=hash_password("StrongAdminPass123!"),
            role="admin",
        )

        self.support_id = database.create_admin(
            full_name="Support User",
            email="support@shopbd.com",
            password_hash=hash_password("StrongSupportPass123!"),
            role="support",
        )

        self.super_headers = self.get_admin_headers(self.super_admin_id)

        self.admin_headers = self.get_admin_headers(self.admin_id)

        self.support_headers = self.get_admin_headers(self.support_id)

    # ========================================================
    # HELPERS
    # ========================================================

    def get_admin_headers(self, admin_id):
        token = create_admin_access_token(admin_id)

        return {
            "Authorization": f"Bearer {token}",
        }

    def list_orders(self, headers, params=None):
        return self.client.get(
            "/admin/orders",
            headers=headers,
            params=params,
        )

    def get_order_details(self, order_id, headers):
        return self.client.get(
            f"/admin/orders/{order_id}",
            headers=headers,
        )

    # ========================================================
    # AUTHENTICATION TESTS
    # ========================================================

    def test_order_list_rejects_missing_token(self):
        response = self.client.get("/admin/orders")

        self.assertEqual(response.status_code, 401)

    def test_order_list_rejects_invalid_token(self):
        response = self.client.get(
            "/admin/orders",
            headers={
                "Authorization": "Bearer invalid.jwt.token",
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_order_details_rejects_missing_token(self):
        response = self.client.get(
            f"/admin/orders/{self.order_id}",
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_token_cannot_access_admin_orders(self):
        response = self.client.get(
            "/admin/orders",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 401)

    # ========================================================
    # RBAC TESTS
    # ========================================================

    def test_super_admin_can_list_orders(self):
        response = self.list_orders(self.super_headers)

        self.assertEqual(response.status_code, 200)

    def test_admin_can_list_orders(self):
        response = self.list_orders(self.admin_headers)

        self.assertEqual(response.status_code, 200)

    def test_support_cannot_list_orders(self):
        response = self.list_orders(self.support_headers)

        self.assertEqual(response.status_code, 403)

    def test_super_admin_can_view_order_details(self):
        response = self.get_order_details(
            self.order_id,
            self.super_headers,
        )

        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_order_details(self):
        response = self.get_order_details(
            self.order_id,
            self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

    def test_support_cannot_view_order_details(self):
        response = self.get_order_details(
            self.order_id,
            self.support_headers,
        )

        self.assertEqual(response.status_code, 403)

    # ========================================================
    # ORDER LIST TESTS
    # ========================================================

    def test_order_list_returns_expected_response(self):
        response = self.list_orders(self.admin_headers)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("items", data)
        self.assertIn("total", data)
        self.assertIn("limit", data)
        self.assertIn("offset", data)

        self.assertGreaterEqual(data["total"], 3)
        self.assertEqual(data["limit"], 50)
        self.assertEqual(data["offset"], 0)

    def test_order_list_contains_customer_information(self):
        response = self.list_orders(self.admin_headers)

        self.assertEqual(response.status_code, 200)

        orders = response.json()["items"]

        matching_order = next(
            (order for order in orders if order["order_id"] == self.order_id),
            None,
        )

        self.assertIsNotNone(matching_order)

        self.assertEqual(
            matching_order["customer_id"],
            self.customer_id,
        )

        self.assertEqual(
            matching_order["customer_name"],
            "Order Test Customer",
        )

        self.assertEqual(
            matching_order["customer_email"],
            "order-test@example.com",
        )

    def test_order_list_supports_pagination(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "limit": 2,
                "offset": 1,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["limit"], 2)
        self.assertEqual(data["offset"], 1)
        self.assertEqual(len(data["items"]), 2)

    def test_order_list_searches_customer_name(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "search": "Order Test Customer",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertGreaterEqual(data["total"], 1)

        self.assertTrue(
            all(
                order["customer_name"] == "Order Test Customer"
                for order in data["items"]
            )
        )

    def test_order_list_searches_customer_email(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "search": "order-test@example.com",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertGreaterEqual(
            response.json()["total"],
            1,
        )

    def test_order_list_searches_order_id(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "search": self.order_id,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total"], 1)
        self.assertEqual(
            data["items"][0]["order_id"],
            self.order_id,
        )

    # ========================================================
    # STATUS FILTER TESTS
    # ========================================================

    def test_order_list_filters_by_status(self):
        database.update_order_status(
            self.order_id,
            "confirmed",
        )

        response = self.list_orders(
            self.admin_headers,
            params={
                "status": "confirmed",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertGreaterEqual(data["total"], 1)

        self.assertTrue(all(order["status"] == "confirmed" for order in data["items"]))

    def test_order_list_status_filter_is_case_insensitive(self):
        database.update_order_status(
            self.order_id,
            "confirmed",
        )

        response = self.list_orders(
            self.admin_headers,
            params={
                "status": "CONFIRMED",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(
            response.json()["total"],
            1,
        )

    def test_order_list_rejects_invalid_status(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "status": "invalid_status",
            },
        )

        self.assertEqual(response.status_code, 400)

    # ========================================================
    # QUERY VALIDATION TESTS
    # ========================================================

    def test_order_list_rejects_limit_above_maximum(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "limit": 101,
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_order_list_rejects_zero_limit(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "limit": 0,
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_order_list_rejects_negative_offset(self):
        response = self.list_orders(
            self.admin_headers,
            params={
                "offset": -1,
            },
        )

        self.assertEqual(response.status_code, 422)

    # ========================================================
    # ORDER DETAILS TESTS
    # ========================================================

    def test_order_details_returns_expected_information(self):
        response = self.get_order_details(
            self.order_id,
            self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["order_id"], self.order_id)
        self.assertEqual(data["customer_id"], self.customer_id)

        self.assertEqual(
            data["customer_name"],
            "Order Test Customer",
        )

        self.assertEqual(
            data["customer_email"],
            "order-test@example.com",
        )

        self.assertEqual(
            data["delivery_address"],
            "House 10, Road 5, Dhaka",
        )

    def test_order_details_includes_order_items(self):
        response = self.get_order_details(
            self.order_id,
            self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(len(data["items"]), 1)

        item = data["items"][0]

        self.assertEqual(
            item["product_name"],
            "Wireless Mouse",
        )

        self.assertEqual(item["quantity"], 2)
        self.assertEqual(item["unit_price_paisa"], 125000)

    def test_order_details_returns_404_for_unknown_order(self):
        response = self.get_order_details(
            "nonexistent-order-id",
            self.admin_headers,
        )

        self.assertEqual(response.status_code, 404)

    # ========================================================
    # RESPONSE SECURITY TESTS
    # ========================================================

    def test_order_list_does_not_expose_sensitive_fields(self):
        response = self.list_orders(self.admin_headers)

        self.assertEqual(response.status_code, 200)

        forbidden_fields = {
            "password_hash",
            "delivery_address",
            "customer_phone_last4",
        }

        for order in response.json()["items"]:
            for field in forbidden_fields:
                self.assertNotIn(field, order)

    def test_order_details_does_not_expose_password_hash(self):
        response = self.get_order_details(
            self.order_id,
            self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertNotIn("password_hash", data)
        self.assertNotIn("customer_phone_last4", data)

    # ========================================================
    # DATABASE ERROR HANDLING TESTS
    # ========================================================

    def test_order_list_handles_database_error(self):
        with patch(
            "app.api.order_management.list_admin_orders",
            side_effect=sqlite3.OperationalError("Database unavailable"),
        ):
            response = self.list_orders(self.admin_headers)

        self.assertEqual(response.status_code, 503)

    def test_order_details_handles_database_error(self):
        with patch(
            "app.api.order_management.get_admin_order_details",
            side_effect=sqlite3.OperationalError("Database unavailable"),
        ):
            response = self.get_order_details(
                self.order_id,
                self.admin_headers,
            )

        self.assertEqual(response.status_code, 503)

    # ========================================================
    # ORDER ACCESS AUDIT TESTS
    # ========================================================

    def _get_order_audit_records(self, action):
        result = database.get_audit_logs(
            limit=50,
            offset=0,
            action=action,
            entity_type="order",
        )

        return result["items"]

    def test_admin_order_list_access_creates_audit_log(self):
        response = self.list_orders(self.admin_headers)

        self.assertEqual(response.status_code, 200)

        records = self._get_order_audit_records("admin_order_list_viewed")

        actor_records = [
            record for record in records if record["admin_id"] == self.admin_id
        ]

        self.assertEqual(len(actor_records), 1)

        record = actor_records[0]

        self.assertEqual(
            record["entity_type"],
            "order",
        )

    def test_super_admin_order_list_access_creates_audit_log(self):
        response = self.list_orders(self.super_headers)

        self.assertEqual(response.status_code, 200)

        records = self._get_order_audit_records("admin_order_list_viewed")

        actor_records = [
            record for record in records if record["admin_id"] == self.super_admin_id
        ]

        self.assertEqual(len(actor_records), 1)

    def test_admin_order_details_access_creates_audit_log(self):
        response = self.get_order_details(
            self.order_id,
            self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

        records = self._get_order_audit_records("admin_order_details_viewed")

        actor_records = [
            record
            for record in records
            if record["admin_id"] == self.admin_id
            and record["entity_id"] == self.order_id
        ]

        self.assertEqual(len(actor_records), 1)

    def test_super_admin_order_details_access_creates_audit_log(self):
        response = self.get_order_details(
            self.order_id,
            self.super_headers,
        )

        self.assertEqual(response.status_code, 200)

        records = self._get_order_audit_records("admin_order_details_viewed")

        actor_records = [
            record
            for record in records
            if record["admin_id"] == self.super_admin_id
            and record["entity_id"] == self.order_id
        ]

        self.assertEqual(len(actor_records), 1)

    def test_support_order_access_denial_creates_audit_log(self):
        response = self.list_orders(self.support_headers)

        self.assertEqual(response.status_code, 403)

        result = database.get_audit_logs(
            limit=50,
            offset=0,
            action="admin_access_denied",
            entity_type="system",
        )

        actor_records = [
            record
            for record in result["items"]
            if record["admin_id"] == self.support_id
        ]

        self.assertEqual(len(actor_records), 1)

        record = actor_records[0]

        self.assertEqual(record["entity_type"], "system")

        details = record["details"]

        self.assertEqual(details["path"], "/admin/orders")
        self.assertEqual(details["method"], "GET")
        self.assertEqual(details["actor_role"], "support")
        self.assertIn("admin", details["required_roles"])
        self.assertIn("super_admin", details["required_roles"])

    def test_order_list_succeeds_when_audit_logging_fails(self):
        with patch(
            "app.api.order_management.create_audit_log",
            side_effect=sqlite3.OperationalError("Audit database unavailable"),
        ):
            response = self.list_orders(self.admin_headers)

        self.assertEqual(response.status_code, 200)

    def test_order_details_succeeds_when_audit_logging_fails(self):
        with patch(
            "app.api.order_management.create_audit_log",
            side_effect=sqlite3.OperationalError("Audit database unavailable"),
        ):
            response = self.get_order_details(
                self.order_id,
                self.admin_headers,
            )

        self.assertEqual(response.status_code, 200)

    def test_support_denial_remains_403_when_audit_logging_fails(self):
        with patch(
            "app.api.dependencies.create_audit_log",
            side_effect=sqlite3.OperationalError("Audit database unavailable"),
        ):
            response = self.list_orders(self.support_headers)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            response.json()["detail"],
            "You do not have permission to perform this action.",
        )


if __name__ == "__main__":
    unittest.main()
