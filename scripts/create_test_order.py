import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import settings
from app.db import database


TEST_CUSTOMER_ID = "418d557c-8d01-4e64-8f7c-87ca17d05bed"
TEST_PHONE_LAST4 = "1234"
TEST_ADDRESS = "TEST ONLY - DO NOT SHIP - ShopBD QA"

TEST_ITEMS = [
    {
        "product_name": "[TEST] T-Shirt",
        "quantity": 2,
        "unit_price_paisa": 50000,
    },
    {
        "product_name": "[TEST] Mug",
        "quantity": 1,
        "unit_price_paisa": 30000,
    },
]

EXPECTED_TOTAL_PAISA = 130000


def main():
    calculated_total = sum(
        item["quantity"] * item["unit_price_paisa"]
        for item in TEST_ITEMS
    )

    if calculated_total != EXPECTED_TOTAL_PAISA:
        raise ValueError(
            f"Total mismatch: expected {EXPECTED_TOTAL_PAISA}, "
            f"calculated {calculated_total}"
        )

    # Verify customer and prevent duplicate test orders.
    with database.get_db_connection() as connection:
        customer = connection.execute(
            """
            SELECT customer_id, full_name, is_active
            FROM customers
            WHERE customer_id = ?
            """,
            (TEST_CUSTOMER_ID,),
        ).fetchone()

        if customer is None:
            raise RuntimeError("Test customer was not found.")

        if not customer["is_active"]:
            raise RuntimeError("Test customer is inactive.")

        existing = connection.execute(
            """
            SELECT order_id
            FROM orders
            WHERE customer_id = ?
              AND delivery_address = ?
            LIMIT 1
            """,
            (TEST_CUSTOMER_ID, TEST_ADDRESS),
        ).fetchone()

    if existing:
        print("STOP: This test order already exists.")
        print("Existing Order ID:", existing["order_id"])
        return

    print("\n===== TEST ORDER PREVIEW =====")
    print("Database:", settings.DB_PATH)
    print("Customer:", customer["full_name"])
    print("Customer ID:", TEST_CUSTOMER_ID)
    print("Phone last 4 (synthetic):", TEST_PHONE_LAST4)
    print("Delivery address:", TEST_ADDRESS)

    for item in TEST_ITEMS:
        subtotal = item["quantity"] * item["unit_price_paisa"]
        print(
            f'{item["product_name"]}: '
            f'{item["quantity"]} x '
            f'৳{item["unit_price_paisa"] / 100:.2f} '
            f'= ৳{subtotal / 100:.2f}'
        )

    print(f"\nTotal: ৳{calculated_total / 100:.2f}")
    print("Status: pending")
    print("\nThis is a synthetic test order. DO NOT SHIP.")

    confirmation = input(
        '\nTo create this order, type CREATE TEST ORDER: '
    ).strip()

    if confirmation != "CREATE TEST ORDER":
        print("CANCELLED: No order was created.")
        return

    order_id = database.create_order(
        customer_id=TEST_CUSTOMER_ID,
        customer_phone_last4=TEST_PHONE_LAST4,
        total_amount_paisa=calculated_total,
        delivery_address=TEST_ADDRESS,
        items=TEST_ITEMS,
        currency="BDT",
    )

    print("\nSUCCESS: Test order created.")
    print("Order ID:", order_id)

    # Read back the saved order for verification.
    with database.get_db_connection() as connection:
        order = connection.execute(
            """
            SELECT order_id, status, total_amount_paisa, currency
            FROM orders
            WHERE order_id = ?
            """,
            (order_id,),
        ).fetchone()

        items = connection.execute(
            """
            SELECT product_name, quantity, unit_price_paisa
            FROM order_items
            WHERE order_id = ?
            """,
            (order_id,),
        ).fetchall()

    print("\n===== SAVED ORDER VERIFICATION =====")
    print("Order:", dict(order))
    print("Saved items:")

    for item in items:
        print(dict(item))

    if (
        order is None
        or order["total_amount_paisa"] != calculated_total
        or len(items) != len(TEST_ITEMS)
    ):
        raise RuntimeError("Saved order verification failed.")

    print("\nPASS: Saved order and items verified.")


if __name__ == "__main__":
    main()
