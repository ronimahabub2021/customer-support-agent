import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import create_access_token
from app.db import database
from main import app


class OrderAPITestBase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "orders_api_test.db"

        self.db_patcher = patch.object(database, "DB_PATH", self.db_path)
        self.jwt_patcher = patch.object(
            settings,
            "JWT_SECRET_KEY",
            SecretStr("orders-test-secret-key-123456789"),
        )
        self.rate_limit_patcher = patch.object(
            limiter,
            "enabled",
            False,
            create=True,
        )

        self.db_patcher.start()
        self.jwt_patcher.start()
        self.rate_limit_patcher.start()

        database.init_db()

        self.client = TestClient(app)
        self.client.__enter__()

        self.customer_id = database.create_customer(
            full_name="Order Test Customer",
            email="order-test@example.com",
            password_hash="test-password-hash",
        )

        self.other_customer_id = database.create_customer(
            full_name="Other Test Customer",
            email="other-test@example.com",
            password_hash="other-password-hash",
        )

        self.order_id = self.create_order(
            customer_id=self.customer_id,
        )

        self.other_order_id = self.create_order(
            customer_id=self.other_customer_id,
        )

        self.second_order_id = self.create_order(
            customer_id=self.customer_id,
            phone_last4="7788",
        )

        self.customer_token = create_access_token(
            data={"sub": self.customer_id},
        )

        self.other_customer_token = create_access_token(
            data={"sub": self.other_customer_id},
        )

        self.auth_headers = {
            "Authorization": f"Bearer {self.customer_token}",
        }

        self.other_auth_headers = {
            "Authorization": f"Bearer {self.other_customer_token}",
        }

    def tearDown(self):
        self.client.__exit__(None, None, None)

        self.rate_limit_patcher.stop()
        self.jwt_patcher.stop()
        self.db_patcher.stop()

        self.temp_dir.cleanup()

    def create_order(
        self,
        customer_id: str,
        phone_last4: str = "1234",
    ) -> str:
        return database.create_order(
            customer_id=customer_id,
            customer_phone_last4=phone_last4,
            total_amount_paisa=250000,
            delivery_address="House 10, Road 5, Dhaka",
            items=[
                {
                    "product_name": "Wireless Mouse",
                    "quantity": 2,
                    "unit_price_paisa": 125000,
                }
            ],
        )

    def verify_order(
        self,
        order_id: str,
        headers: dict | None = None,
        phone_last4: str = "1234",
    ):
        request_headers = dict(headers or self.auth_headers)

        return self.client.post(
            f"/orders/{order_id}/verify",
            headers=request_headers,
            json={"phone_last4": phone_last4},
        )

    def create_verification_token(
        self,
        customer_id: str | None = None,
        order_id: str | None = None,
        purpose: str = "order_verification",
        expires_delta: timedelta | None = None,
    ) -> str:
        token_data = {
            "sub": customer_id or self.customer_id,
            "purpose": purpose,
            "order_id": order_id or self.order_id,
        }

        return create_access_token(
            data=token_data,
            expires_delta=expires_delta or timedelta(minutes=5),
        )

    def detail_headers(
        self,
        verification_token: str,
        auth_headers: dict | None = None,
    ) -> dict:
        headers = dict(auth_headers or self.auth_headers)
        headers["X-Order-Verification-Token"] = verification_token
        return headers
