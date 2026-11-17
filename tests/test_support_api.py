import unittest
from unittest.mock import patch

from app.core.security import (
    create_admin_access_token,
    hash_password,
)
from app.db import database
from tests.order_test_helpers import OrderAPITestBase


class TestSupportAPI(OrderAPITestBase):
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

        self.session_counter = 0

    # ========================================================
    # HELPERS
    # ========================================================

    def get_admin_headers(self, admin_id):
        token = create_admin_access_token(admin_id)

        return {
            "Authorization": f"Bearer {token}",
        }

    def create_support_conversation(self):
        self.session_counter += 1

        session_id = database.create_session(
            session_token=(f"support-api-test-session-{self.session_counter}")
        )

        conversation = database.create_support_conversation(session_id)

        self.assertIsNotNone(conversation)

        return conversation

    def list_conversations(self, headers, params=None):
        return self.client.get(
            "/admin/support/conversations",
            headers=headers,
            params=params,
        )

    # ========================================================
    # AUTHENTICATION TESTS
    # ========================================================

    def test_conversation_list_rejects_missing_token(self):
        response = self.client.get("/admin/support/conversations")

        self.assertEqual(response.status_code, 401)

    def test_conversation_list_rejects_invalid_token(self):
        response = self.client.get(
            "/admin/support/conversations",
            headers={
                "Authorization": "Bearer invalid.jwt.token",
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_token_cannot_access_support_api(self):
        response = self.list_conversations(self.auth_headers)

        self.assertEqual(response.status_code, 401)

    # ========================================================
    # ROLE-BASED ACCESS CONTROL TESTS
    # ========================================================

    def test_super_admin_can_list_support_conversations(self):
        response = self.list_conversations(self.super_headers)

        self.assertEqual(response.status_code, 200)

    def test_admin_can_list_support_conversations(self):
        response = self.list_conversations(self.admin_headers)

        self.assertEqual(response.status_code, 200)

    def test_support_can_list_support_conversations(self):
        response = self.list_conversations(self.support_headers)

        self.assertEqual(response.status_code, 200)

    # ========================================================
    # CONVERSATION LIST TESTS
    # ========================================================

    def test_conversation_list_returns_expected_response(self):
        conversation = self.create_support_conversation()

        response = self.list_conversations(self.admin_headers)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("items", data)
        self.assertEqual(data["limit"], 50)
        self.assertEqual(data["offset"], 0)

        self.assertEqual(len(data["items"]), 1)

        item = data["items"][0]

        self.assertEqual(
            item["conversation_id"],
            conversation["conversation_id"],
        )
        self.assertEqual(item["session_id"], conversation["session_id"])
        self.assertEqual(item["status"], "open")
        self.assertEqual(item["priority"], "normal")

        self.assertIsNone(item["customer_id"])
        self.assertIsNone(item["customer_name"])

    def test_conversation_list_includes_registered_customer_data(self):
        customer_id = database.create_customer(
            full_name="Registered Support Customer",
            email="registered-support@example.com",
            password_hash="test-customer-password-hash",
        )

        session_id = database.create_session(
            session_token="registered-support-api-test-session",
            customer_id=customer_id,
        )

        conversation = database.create_support_conversation(session_id)

        response = self.list_conversations(self.admin_headers)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        item = next(
            item
            for item in data["items"]
            if item["conversation_id"] == conversation["conversation_id"]
        )

        self.assertEqual(item["customer_id"], customer_id)
        self.assertEqual(
            item["customer_name"],
            "Registered Support Customer",
        )

    def test_conversation_list_can_filter_by_status(self):
        conversation = self.create_support_conversation()

        update_response = self.client.patch(
            (f"/admin/support/conversations/{conversation['conversation_id']}/status"),
            headers=self.admin_headers,
            json={"status": "pending"},
        )

        self.assertEqual(update_response.status_code, 200)

        pending_response = self.list_conversations(
            self.admin_headers,
            params={"status": "pending"},
        )

        self.assertEqual(pending_response.status_code, 200)

        pending_items = pending_response.json()["items"]

        self.assertEqual(len(pending_items), 1)
        self.assertEqual(
            pending_items[0]["conversation_id"],
            conversation["conversation_id"],
        )
        self.assertEqual(pending_items[0]["status"], "pending")

        open_response = self.list_conversations(
            self.admin_headers,
            params={"status": "open"},
        )

        self.assertEqual(open_response.status_code, 200)
        self.assertEqual(open_response.json()["items"], [])

    def test_conversation_list_rejects_invalid_status(self):
        response = self.list_conversations(
            self.admin_headers,
            params={"status": "invalid"},
        )

        self.assertEqual(response.status_code, 400)

    # ========================================================
    # PAGINATION TESTS
    # ========================================================

    def test_conversation_list_supports_limit_and_offset(self):
        for _ in range(3):
            self.create_support_conversation()

        full_response = self.list_conversations(self.admin_headers)

        self.assertEqual(full_response.status_code, 200)

        all_items = full_response.json()["items"]

        self.assertEqual(len(all_items), 3)

        response = self.list_conversations(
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

        self.assertEqual(
            [item["conversation_id"] for item in data["items"]],
            [item["conversation_id"] for item in all_items[1:3]],
        )

    def test_conversation_list_rejects_limit_below_minimum(self):
        response = self.list_conversations(
            self.admin_headers,
            params={"limit": 0},
        )

        self.assertEqual(response.status_code, 422)

    def test_conversation_list_rejects_limit_above_maximum(self):
        response = self.list_conversations(
            self.admin_headers,
            params={"limit": 101},
        )

        self.assertEqual(response.status_code, 422)

    def test_conversation_list_rejects_negative_offset(self):
        response = self.list_conversations(
            self.admin_headers,
            params={"offset": -1},
        )

        self.assertEqual(response.status_code, 422)

    # ========================================================
    # CONVERSATION DETAILS TESTS
    # ========================================================

    def test_get_conversation_details_returns_messages(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        database.save_support_message(
            conversation_id=conversation_id,
            sender_type="customer",
            content="Where is my order?",
        )

        database.save_support_message(
            conversation_id=conversation_id,
            sender_type="admin",
            content="Let me check your order.",
            sender_admin_id=self.admin_id,
        )

        response = self.client.get(
            f"/admin/support/conversations/{conversation_id}",
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["conversation_id"], conversation_id)
        self.assertEqual(data["status"], "open")
        self.assertEqual(data["priority"], "normal")
        self.assertEqual(len(data["messages"]), 2)

        self.assertEqual(
            data["messages"][0]["content"],
            "Where is my order?",
        )

        self.assertEqual(
            data["messages"][1]["sender_type"],
            "admin",
        )

    def test_get_conversation_details_includes_registered_customer_data(self):
        customer_id = database.create_customer(
            full_name="Registered Detail Customer",
            email="registered-detail@example.com",
            password_hash="test-customer-password-hash",
        )

        session_id = database.create_session(
            session_token="registered-detail-api-test-session",
            customer_id=customer_id,
        )

        conversation = database.create_support_conversation(session_id)

        response = self.client.get(
            f"/admin/support/conversations/{conversation['conversation_id']}",
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["customer_id"], customer_id)
        self.assertEqual(
            data["customer_name"],
            "Registered Detail Customer",
        )

    def test_get_conversation_details_returns_404_for_missing_conversation(self):
        response = self.client.get(
            "/admin/support/conversations/nonexistent-id",
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 404)

    # ========================================================
    # MESSAGE RETRIEVAL TESTS
    # ========================================================

    def test_get_support_messages_returns_messages(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        database.save_support_message(
            conversation_id=conversation_id,
            sender_type="customer",
            content="Hello support",
        )

        response = self.client.get(
            f"/admin/support/conversations/{conversation_id}/messages",
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 200)

        messages = response.json()

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["content"], "Hello support")
        self.assertEqual(messages[0]["sender_type"], "customer")

    def test_get_support_messages_supports_pagination(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        for index in range(3):
            database.save_support_message(
                conversation_id=conversation_id,
                sender_type="customer",
                content=f"Message {index + 1}",
            )

        response = self.client.get(
            f"/admin/support/conversations/{conversation_id}/messages",
            headers=self.admin_headers,
            params={
                "limit": 2,
                "offset": 1,
            },
        )

        self.assertEqual(response.status_code, 200)

        messages = response.json()

        self.assertEqual(len(messages), 2)
        self.assertEqual(
            [message["content"] for message in messages],
            ["Message 2", "Message 3"],
        )

    def test_get_support_messages_returns_404_for_missing_conversation(self):
        response = self.client.get(
            "/admin/support/conversations/nonexistent-id/messages",
            headers=self.admin_headers,
        )

        self.assertEqual(response.status_code, 404)

    # ========================================================
    # SEND ADMIN MESSAGE TESTS
    # ========================================================

    def test_admin_can_send_support_message(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.post(
            f"/admin/support/conversations/{conversation_id}/messages",
            headers=self.admin_headers,
            json={
                "content": "Your order is being processed.",
            },
        )

        self.assertEqual(response.status_code, 201)

        data = response.json()

        self.assertEqual(data["conversation_id"], conversation_id)
        self.assertEqual(data["sender_type"], "admin")
        self.assertEqual(data["sender_admin_id"], self.admin_id)
        self.assertEqual(
            data["content"],
            "Your order is being processed.",
        )

        self.assertIn("message_id", data)
        self.assertIn("created_at", data)

    def test_send_support_message_rejects_empty_content(self):
        conversation = self.create_support_conversation()

        response = self.client.post(
            f"/admin/support/conversations/{conversation['conversation_id']}/messages",
            headers=self.admin_headers,
            json={
                "content": "",
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_send_support_message_returns_404_for_missing_conversation(self):
        response = self.client.post(
            "/admin/support/conversations/nonexistent-id/messages",
            headers=self.admin_headers,
            json={
                "content": "Test message",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_send_support_message_rejects_whitespace_content(self):
        conversation = self.create_support_conversation()

        response = self.client.post(
            f"/admin/support/conversations/{conversation['conversation_id']}/messages",
            headers=self.admin_headers,
            json={
                "content": "   \n\t ",
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_send_support_message_accepts_maximum_length_content(self):
        conversation = self.create_support_conversation()

        response = self.client.post(
            f"/admin/support/conversations/{conversation['conversation_id']}/messages",
            headers=self.admin_headers,
            json={
                "content": "A" * 5000,
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.json()["content"]), 5000)

    def test_send_support_message_rejects_content_over_maximum_length(self):
        conversation = self.create_support_conversation()

        response = self.client.post(
            f"/admin/support/conversations/{conversation['conversation_id']}/messages",
            headers=self.admin_headers,
            json={
                "content": "A" * 5001,
            },
        )

        self.assertEqual(response.status_code, 422)

    # ========================================================
    # SUPPORT AND SUPER ADMIN MUTATION PERMISSION TESTS
    # ========================================================

    def test_support_can_send_support_message(self):
        conversation = self.create_support_conversation()

        response = self.client.post(
            f"/admin/support/conversations/{conversation['conversation_id']}/messages",
            headers=self.support_headers,
            json={"content": "Support role test message"},
        )

        self.assertEqual(response.status_code, 201)

    def test_super_admin_can_send_support_message(self):
        conversation = self.create_support_conversation()

        response = self.client.post(
            f"/admin/support/conversations/{conversation['conversation_id']}/messages",
            headers=self.super_headers,
            json={"content": "Super admin test message"},
        )

        self.assertEqual(response.status_code, 201)

    def test_support_can_assign_support_conversation(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/assign",
            headers=self.support_headers,
            json={"admin_id": self.support_id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["assigned_admin_id"],
            self.support_id,
        )

    def test_super_admin_can_assign_support_conversation(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/assign",
            headers=self.super_headers,
            json={"admin_id": self.support_id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["assigned_admin_id"],
            self.support_id,
        )

    def test_support_can_update_conversation_status(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/status",
            headers=self.support_headers,
            json={"status": "resolved"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "resolved")

    def test_super_admin_can_update_conversation_status(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/status",
            headers=self.super_headers,
            json={"status": "resolved"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "resolved")

    def test_support_can_update_conversation_priority(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/priority",
            headers=self.support_headers,
            json={"priority": "urgent"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["priority"], "urgent")

    def test_super_admin_can_update_conversation_priority(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/priority",
            headers=self.super_headers,
            json={"priority": "urgent"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["priority"], "urgent")

    # ========================================================
    # CUSTOMER MUTATION SECURITY TESTS
    # ========================================================

    def test_customer_cannot_send_support_message(self):
        conversation = self.create_support_conversation()

        response = self.client.post(
            f"/admin/support/conversations/{conversation['conversation_id']}/messages",
            headers=self.auth_headers,
            json={"content": "Unauthorized customer message"},
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_cannot_assign_support_conversation(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/assign",
            headers=self.auth_headers,
            json={"admin_id": self.support_id},
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_cannot_update_conversation_status(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/status",
            headers=self.auth_headers,
            json={"status": "resolved"},
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_cannot_update_conversation_priority(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/priority",
            headers=self.auth_headers,
            json={"priority": "urgent"},
        )

        self.assertEqual(response.status_code, 401)

    # ========================================================
    # ASSIGN CONVERSATION TESTS
    # ========================================================

    def test_admin_can_assign_support_conversation(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.patch(
            f"/admin/support/conversations/{conversation_id}/assign",
            headers=self.admin_headers,
            json={
                "admin_id": self.support_id,
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["conversation_id"], conversation_id)
        self.assertEqual(data["assigned_admin_id"], self.support_id)
        self.assertEqual(data["messages"], [])

    def test_assign_conversation_rejects_nonexistent_admin(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/assign",
            headers=self.admin_headers,
            json={
                "admin_id": "nonexistent-admin-id",
            },
        )

        self.assertEqual(response.status_code, 400)

    # ========================================================
    # UPDATE CONVERSATION STATUS TESTS
    # ========================================================

    def test_admin_can_update_conversation_status(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.patch(
            f"/admin/support/conversations/{conversation_id}/status",
            headers=self.admin_headers,
            json={
                "status": "resolved",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["conversation_id"], conversation_id)
        self.assertEqual(data["status"], "resolved")
        self.assertIsNotNone(data["resolved_at"])
        self.assertEqual(data["messages"], [])

    def test_update_conversation_status_rejects_invalid_status(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/status",
            headers=self.admin_headers,
            json={
                "status": "invalid",
            },
        )

        self.assertEqual(response.status_code, 422)

    # ========================================================
    # UPDATE CONVERSATION PRIORITY TESTS
    # ========================================================

    def test_admin_can_update_conversation_priority(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.patch(
            f"/admin/support/conversations/{conversation_id}/priority",
            headers=self.admin_headers,
            json={
                "priority": "urgent",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["conversation_id"], conversation_id)
        self.assertEqual(data["priority"], "urgent")
        self.assertEqual(data["messages"], [])

    def test_update_conversation_priority_rejects_invalid_priority(self):
        conversation = self.create_support_conversation()

        response = self.client.patch(
            f"/admin/support/conversations/{conversation['conversation_id']}/priority",
            headers=self.admin_headers,
            json={
                "priority": "critical",
            },
        )

        self.assertEqual(response.status_code, 422)

    # ========================================================
    # SUPPORT AUDIT LOG HELPERS
    # ========================================================

    def _get_support_audit_record(self, action, conversation_id):
        result = database.get_audit_logs(
            limit=50,
            offset=0,
            action=action,
            entity_type="chat",
        )

        actor_records = [
            record
            for record in result["items"]
            if record["admin_id"] == self.admin_id
            and record["entity_id"] == conversation_id
        ]

        self.assertEqual(
            len(actor_records),
            1,
            f"Expected exactly one audit record for action: {action}",
        )

        return actor_records[0]

    # ========================================================
    # SUPPORT AUDIT LOG CREATION TESTS
    # ========================================================

    def test_sending_support_message_creates_audit_log(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.post(
            f"/admin/support/conversations/{conversation_id}/messages",
            headers=self.admin_headers,
            json={"content": "Audit test message"},
        )

        self.assertEqual(response.status_code, 201)

        message_id = response.json()["message_id"]

        record = self._get_support_audit_record(
            "support_message_sent",
            conversation_id,
        )

        self.assertEqual(record["admin_id"], self.admin_id)
        self.assertEqual(record["entity_type"], "chat")
        self.assertEqual(record["entity_id"], conversation_id)
        self.assertEqual(
            record["details"],
            {
                "sender_type": "admin",
                "message_id": message_id,
            },
        )

    def test_assigning_support_conversation_creates_audit_log(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.patch(
            f"/admin/support/conversations/{conversation_id}/assign",
            headers=self.admin_headers,
            json={"admin_id": self.support_id},
        )

        self.assertEqual(response.status_code, 200)

        record = self._get_support_audit_record(
            "support_conversation_assigned",
            conversation_id,
        )

        self.assertEqual(record["admin_id"], self.admin_id)
        self.assertEqual(record["entity_type"], "chat")
        self.assertEqual(record["entity_id"], conversation_id)
        self.assertEqual(
            record["details"],
            {"assigned_admin_id": self.support_id},
        )

    def test_updating_support_status_creates_audit_log(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.patch(
            f"/admin/support/conversations/{conversation_id}/status",
            headers=self.admin_headers,
            json={"status": "resolved"},
        )

        self.assertEqual(response.status_code, 200)

        record = self._get_support_audit_record(
            "support_conversation_status_updated",
            conversation_id,
        )

        self.assertEqual(record["admin_id"], self.admin_id)
        self.assertEqual(record["entity_type"], "chat")
        self.assertEqual(record["entity_id"], conversation_id)
        self.assertEqual(
            record["details"],
            {
                "old_status": "open",
                "new_status": "resolved",
            },
        )

    def test_updating_support_priority_creates_audit_log(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        response = self.client.patch(
            f"/admin/support/conversations/{conversation_id}/priority",
            headers=self.admin_headers,
            json={"priority": "urgent"},
        )

        self.assertEqual(response.status_code, 200)

        record = self._get_support_audit_record(
            "support_conversation_priority_updated",
            conversation_id,
        )

        self.assertEqual(record["admin_id"], self.admin_id)
        self.assertEqual(record["entity_type"], "chat")
        self.assertEqual(record["entity_id"], conversation_id)
        self.assertEqual(
            record["details"],
            {
                "old_priority": "normal",
                "new_priority": "urgent",
            },
        )

    # ========================================================
    # SUPPORT AUDIT FAILURE RESILIENCE TESTS
    # ========================================================

    def test_send_message_succeeds_when_audit_logging_fails(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        with patch(
            "app.api.support.create_audit_log",
            side_effect=RuntimeError("Audit logging unavailable"),
        ):
            response = self.client.post(
                f"/admin/support/conversations/{conversation_id}/messages",
                headers=self.admin_headers,
                json={"content": "Message despite audit failure"},
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json()["content"],
            "Message despite audit failure",
        )

    def test_assignment_succeeds_when_audit_logging_fails(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        with patch(
            "app.api.support.create_audit_log",
            side_effect=RuntimeError("Audit logging unavailable"),
        ):
            response = self.client.patch(
                f"/admin/support/conversations/{conversation_id}/assign",
                headers=self.admin_headers,
                json={"admin_id": self.support_id},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["assigned_admin_id"],
            self.support_id,
        )

    def test_status_update_succeeds_when_audit_logging_fails(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        with patch(
            "app.api.support.create_audit_log",
            side_effect=RuntimeError("Audit logging unavailable"),
        ):
            response = self.client.patch(
                f"/admin/support/conversations/{conversation_id}/status",
                headers=self.admin_headers,
                json={"status": "resolved"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "resolved")

    def test_priority_update_succeeds_when_audit_logging_fails(self):
        conversation = self.create_support_conversation()
        conversation_id = conversation["conversation_id"]

        with patch(
            "app.api.support.create_audit_log",
            side_effect=RuntimeError("Audit logging unavailable"),
        ):
            response = self.client.patch(
                f"/admin/support/conversations/{conversation_id}/priority",
                headers=self.admin_headers,
                json={"priority": "urgent"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["priority"], "urgent")


if __name__ == "__main__":
    unittest.main()
