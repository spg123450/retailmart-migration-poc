"""Verification checks for RetailMart clean synthetic CSVs."""

from pathlib import Path
import pandas as pd

CLEAN_DIR = Path(__file__).resolve().parent.parent / "data_gen" / "output" / "clean"


def verify() -> None:
    customers = pd.read_csv(CLEAN_DIR / "customers.csv")
    products = pd.read_csv(CLEAN_DIR / "products.csv")
    orders = pd.read_csv(CLEAN_DIR / "orders.csv")
    order_items = pd.read_csv(CLEAN_DIR / "order_items.csv")
    payments = pd.read_csv(CLEAN_DIR / "payments.csv")
    inventory = pd.read_csv(CLEAN_DIR / "inventory.csv")

    # 1. Exact row counts
    expected = {
        "customers": (customers, 5_000),
        "products": (products, 1_000),
        "orders": (orders, 50_000),
        "order_items": (order_items, 150_000),
        "payments": (payments, 50_000),
        "inventory": (inventory, 10_000),
    }
    for name, (df, count) in expected.items():
        assert len(df) == count, f"{name}: expected {count}, got {len(df)}"

    # 2. Unexpected nulls (only customers.phone may contain NULLs)
    for name, (df, _) in expected.items():
        for col in df.columns:
            if name == "customers" and col == "phone":
                continue
            nulls = int(df[col].isna().sum())
            assert nulls == 0, f"{name}.{col} has {nulls} unexpected NULLs"

    # 3. Referential integrity (FK checks)
    assert set(orders["customer_id"]).issubset(set(customers["customer_id"]))
    assert set(order_items["order_id"]).issubset(set(orders["order_id"]))
    assert set(order_items["product_id"]).issubset(set(products["product_id"]))
    assert set(payments["order_id"]).issubset(set(orders["order_id"]))
    assert set(inventory["product_id"]).issubset(set(products["product_id"]))

    # 4. Financial consistency
    item_totals = (
        (order_items["quantity"] * order_items["unit_price"])
        .groupby(order_items["order_id"])
        .sum()
        .round(2)
    )
    merged_orders = orders.set_index("order_id")["total_amount"].round(2)
    diff_orders = (merged_orders - item_totals).abs().max()
    assert diff_orders == 0.0, f"Order total mismatch detected: max diff {diff_orders}"

    merged_payments = payments.set_index("order_id")["amount"].round(2)
    diff_payments = (merged_orders - merged_payments).abs().max()
    assert diff_payments == 0.0, f"Payment amount mismatch detected: max diff {diff_payments}"

    # 5. Temporal consistency
    cust_signup = customers.set_index("customer_id")["signup_date"]
    order_dates = pd.to_datetime(orders["order_date"])
    signup_dates = pd.to_datetime(orders["customer_id"].map(cust_signup))
    assert (order_dates >= signup_dates).all(), "Found order_date earlier than signup_date"

    pay_dates = pd.to_datetime(payments["payment_date"])
    assert (pay_dates >= order_dates).all(), "Found payment_date earlier than order_date"

    print("ALL CHECKS PASSED: 266,000 rows verified (counts, nulls, FKs, finance, timestamps).")


if __name__ == "__main__":
    verify()
