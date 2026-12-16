"""
RetailMart Synthetic Enterprise Data Generator (Task 1)
Generates 6 relational tables (~266,000 rows) with strict PK/FK, temporal,
and financial consistency, plus an optional controlled discrepancy dataset.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SEED = 42
NUM_CUSTOMERS = 5_000
NUM_PRODUCTS = 1_000
NUM_ORDERS = 50_000
NUM_ORDER_ITEMS = 150_000
NUM_WAREHOUSES = 10  # 10 warehouses x 1,000 products = 10,000 inventory rows

OUTPUT_ROOT = Path(__file__).resolve().parent / "output"
CLEAN_DIR = OUTPUT_ROOT / "clean"
DIRTY_DIR = OUTPUT_ROOT / "dirty"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def init_seeds(seed: int = SEED) -> tuple[np.random.Generator, Faker]:
    random.seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)
    Faker.seed(seed)
    fake = Faker("en_US")
    return rng, fake


def generate_customers(rng: np.random.Generator, fake: Faker) -> pd.DataFrame:
    logger.info("Generating CUSTOMERS (%d rows)...", NUM_CUSTOMERS)
    customer_ids = np.arange(1, NUM_CUSTOMERS + 1)

    first_names = [fake.first_name() for _ in range(NUM_CUSTOMERS)]
    last_names = [fake.last_name() for _ in range(NUM_CUSTOMERS)]
    emails = [
        f"{fn.lower()}.{ln.lower()}.{cid}@example.com"
        for fn, ln, cid in zip(first_names, last_names, customer_ids)
    ]

    # ~5% legitimately NULL phone numbers to exercise nullable columns
    phones = [
        None if rng.random() < 0.05 else fake.numerify(text="+1-###-###-####")
        for _ in range(NUM_CUSTOMERS)
    ]

    countries = rng.choice(
        ["US", "IN", "UK", "DE", "CA", "AU"],
        size=NUM_CUSTOMERS,
        p=[0.35, 0.25, 0.15, 0.10, 0.08, 0.07],
    )

    start_date = np.datetime64("2022-01-01")
    day_offsets = rng.integers(0, 1461, size=NUM_CUSTOMERS)  # 2022-01-01 to 2025-12-31
    signup_dates = pd.to_datetime(start_date + day_offsets.astype("timedelta64[D]"))

    statuses = rng.choice(
        ["ACTIVE", "INACTIVE", "CHURNED"],
        size=NUM_CUSTOMERS,
        p=[0.78, 0.14, 0.08],
    )

    return pd.DataFrame(
        {
            "customer_id": customer_ids,
            "first_name": first_names,
            "last_name": last_names,
            "email": emails,
            "phone": phones,
            "country": countries,
            "signup_date": signup_dates.strftime("%Y-%m-%d"),
            "customer_status": statuses,
        }
    )


def generate_products(rng: np.random.Generator) -> tuple[pd.DataFrame, np.ndarray]:
    logger.info("Generating PRODUCTS (%d rows)...", NUM_PRODUCTS)
    product_ids = np.arange(1, NUM_PRODUCTS + 1)

    categories = [
        "Electronics",
        "Apparel",
        "Home & Kitchen",
        "Sports",
        "Beauty",
        "Books",
        "Toys",
        "Office Supplies",
    ]
    brands = [
        "ApexGoods",
        "NorthStar",
        "Veloce",
        "Lumina",
        "Crestline",
        "Solstice",
        "Meridian",
        "Kinetix",
        "Oakridge",
        "PulseTech",
    ]
    adjectives = ["Pro", "Essential", "Ultra", "Classic", "Compact", "Deluxe", "Smart", "Eco"]

    chosen_categories = rng.choice(categories, size=NUM_PRODUCTS)
    chosen_brands = rng.choice(brands, size=NUM_PRODUCTS)
    chosen_adjs = rng.choice(adjectives, size=NUM_PRODUCTS)

    product_names = [
        f"{brand} {adj} {cat} Item #{pid}"
        for brand, adj, cat, pid in zip(chosen_brands, chosen_adjs, chosen_categories, product_ids)
    ]

    # Store prices in integer cents ($5.00 to $1,500.00) to avoid float drift
    unit_price_cents = rng.integers(500, 150_001, size=NUM_PRODUCTS)
    unit_prices = np.round(unit_price_cents / 100.0, 2)

    start_date = np.datetime64("2021-01-01")
    day_offsets = rng.integers(0, 1642, size=NUM_PRODUCTS)  # 2021-01-01 to 2025-06-30
    created_dates = pd.to_datetime(start_date + day_offsets.astype("timedelta64[D]"))

    df = pd.DataFrame(
        {
            "product_id": product_ids,
            "product_name": product_names,
            "category": chosen_categories,
            "brand": chosen_brands,
            "unit_price": unit_prices,
            "created_date": created_dates.strftime("%Y-%m-%d"),
        }
    )
    return df, unit_price_cents


def generate_orders_and_items(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    unit_price_cents: np.ndarray,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    logger.info("Generating ORDER_ITEMS (%d rows)...", NUM_ORDER_ITEMS)

    # Guarantee every order (1..NUM_ORDERS) has at least 1 line item
    base_order_ids = np.arange(1, NUM_ORDERS + 1)
    extra_order_ids = rng.integers(1, NUM_ORDERS + 1, size=NUM_ORDER_ITEMS - NUM_ORDERS)
    order_ids = np.concatenate([base_order_ids, extra_order_ids])
    order_ids.sort()

    order_item_ids = np.arange(1, NUM_ORDER_ITEMS + 1)
    product_ids = rng.integers(1, NUM_PRODUCTS + 1, size=NUM_ORDER_ITEMS)
    quantities = rng.integers(1, 6, size=NUM_ORDER_ITEMS)

    item_price_cents = unit_price_cents[product_ids - 1]
    line_total_cents = quantities * item_price_cents

    order_items_df = pd.DataFrame(
        {
            "order_item_id": order_item_ids,
            "order_id": order_ids,
            "product_id": product_ids,
            "quantity": quantities,
            "unit_price": np.round(item_price_cents / 100.0, 2),
        }
    )

    logger.info("Generating ORDERS (%d rows)...", NUM_ORDERS)
    # Exact bottom-up financial aggregation in integer cents
    totals_cents = (
        pd.Series(line_total_cents)
        .groupby(order_ids)
        .sum()
        .reindex(base_order_ids)
        .to_numpy()
    )
    total_amounts = np.round(totals_cents / 100.0, 2)

    customer_ids = rng.integers(1, NUM_CUSTOMERS + 1, size=NUM_ORDERS)

    # Ensure order_date is on or after customer's signup_date (up to 2026-06-30)
    signup_ts = pd.to_datetime(customers_df["signup_date"]).to_numpy(dtype="datetime64[s]")
    order_customer_signups = signup_ts[customer_ids - 1]
    max_order_ts = np.datetime64("2026-06-30T23:59:59", "s")
    max_span_secs = (max_order_ts - order_customer_signups).astype("int64")
    random_offsets_secs = (rng.random(NUM_ORDERS) * max_span_secs).astype("int64")
    order_dates = pd.to_datetime(
        order_customer_signups + random_offsets_secs.astype("timedelta64[s]")
    )

    order_statuses = rng.choice(
        ["COMPLETED", "SHIPPED", "PENDING", "CANCELLED"],
        size=NUM_ORDERS,
        p=[0.72, 0.15, 0.08, 0.05],
    )
    payment_methods = rng.choice(
        ["CREDIT_CARD", "DEBIT_CARD", "UPI", "PAYPAL", "WIRE"],
        size=NUM_ORDERS,
        p=[0.40, 0.22, 0.18, 0.15, 0.05],
    )

    orders_df = pd.DataFrame(
        {
            "order_id": base_order_ids,
            "customer_id": customer_ids,
            "order_date": order_dates.strftime("%Y-%m-%d %H:%M:%S"),
            "order_status": order_statuses,
            "total_amount": total_amounts,
            "payment_method": payment_methods,
        }
    )

    return orders_df, order_items_df


def generate_payments(rng: np.random.Generator, orders_df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Generating PAYMENTS (%d rows)...", NUM_ORDERS)
    payment_ids = np.arange(1, NUM_ORDERS + 1)
    order_ts = pd.to_datetime(orders_df["order_date"])
    delay_secs = rng.integers(0, 901, size=NUM_ORDERS)  # 0 to 15 minutes after order_date
    payment_dates = order_ts + pd.to_timedelta(delay_secs, unit="s")

    payment_statuses = rng.choice(
        ["SUCCESS", "FAILED", "REFUNDED", "PENDING"],
        size=NUM_ORDERS,
        p=[0.88, 0.04, 0.05, 0.03],
    )
    gateways = rng.choice(
        ["STRIPE", "ADYEN", "RAZORPAY", "BRAINTREE"],
        size=NUM_ORDERS,
        p=[0.40, 0.25, 0.20, 0.15],
    )

    return pd.DataFrame(
        {
            "payment_id": payment_ids,
            "order_id": orders_df["order_id"].to_numpy(),
            "payment_date": payment_dates.dt.strftime("%Y-%m-%d %H:%M:%S"),
            "amount": orders_df["total_amount"].to_numpy(),
            "payment_status": payment_statuses,
            "payment_gateway": gateways,
        }
    )


def generate_inventory(rng: np.random.Generator) -> pd.DataFrame:
    total_rows = NUM_WAREHOUSES * NUM_PRODUCTS
    logger.info("Generating INVENTORY (%d rows)...", total_rows)

    warehouses = [f"WH_{i:02d}" for i in range(1, NUM_WAREHOUSES + 1)]
    product_ids = np.tile(np.arange(1, NUM_PRODUCTS + 1), NUM_WAREHOUSES)
    warehouse_ids = np.repeat(warehouses, NUM_PRODUCTS)
    inventory_ids = np.arange(1, total_rows + 1)
    stock_quantities = rng.integers(0, 501, size=total_rows)

    base_ts = np.datetime64("2026-01-01T00:00:00", "s")
    sec_offsets = rng.integers(0, 180 * 86400, size=total_rows)
    last_updated = pd.to_datetime(base_ts + sec_offsets.astype("timedelta64[s]"))

    return pd.DataFrame(
        {
            "inventory_id": inventory_ids,
            "product_id": product_ids,
            "warehouse_id": warehouse_ids,
            "stock_quantity": stock_quantities,
            "last_updated": last_updated.strftime("%Y-%m-%d %H:%M:%S"),
        }
    )


def generate_dirty_datasets(tables: dict[str, pd.DataFrame]) -> list[dict]:
    """Create controlled target-side discrepancy CSVs and return manifest."""
    DIRTY_DIR.mkdir(parents=True, exist_ok=True)
    dirty = {name: df.copy() for name, df in tables.items()}
    manifest: list[dict] = []

    # DISC-01: Missing records in orders
    dirty["orders"] = dirty["orders"][dirty["orders"]["order_id"] <= 49_975].copy()
    manifest.append(
        {
            "id": "DISC-01",
            "table": "orders",
            "type": "missing_records",
            "details": "Removed last 25 rows (order_id 49976 to 50000).",
        }
    )

    # DISC-02: Unexpected NULLs in customers.email
    dirty["customers"].loc[dirty["customers"]["customer_id"] <= 50, "email"] = None
    manifest.append(
        {
            "id": "DISC-02",
            "table": "customers",
            "type": "unexpected_nulls",
            "details": "Set email to NULL for customer_id 1 to 50 (50 rows).",
        }
    )

    # DISC-03: Duplicate records in payments
    dupes = dirty["payments"][dirty["payments"]["payment_id"] <= 10].copy()
    dirty["payments"] = pd.concat([dirty["payments"], dupes], ignore_index=True)
    manifest.append(
        {
            "id": "DISC-03",
            "table": "payments",
            "type": "duplicate_records",
            "details": "Duplicated payment_id 1 to 10 (10 extra rows).",
        }
    )

    # DISC-04: Data type mismatch in inventory.stock_quantity (loaded as STRING in drift DDL)
    dirty["inventory"]["stock_quantity"] = dirty["inventory"]["stock_quantity"].astype(str)
    manifest.append(
        {
            "id": "DISC-04",
            "table": "inventory",
            "type": "data_type_mismatch",
            "details": "stock_quantity stored as STRING in BigQuery drift DDL instead of INT64.",
        }
    )

    # DISC-05: Schema drift (column rename) in payments
    dirty["payments"] = dirty["payments"].rename(columns={"payment_gateway": "gateway_name"})
    manifest.append(
        {
            "id": "DISC-05",
            "table": "payments",
            "type": "schema_drift_rename",
            "details": "Renamed column payment_gateway to gateway_name.",
        }
    )

    # DISC-06: Financial mismatch in orders.total_amount
    mask = dirty["orders"]["order_id"].between(101, 120)
    dirty["orders"].loc[mask, "total_amount"] = np.round(
        dirty["orders"].loc[mask, "total_amount"] + 10.00, 2
    )
    manifest.append(
        {
            "id": "DISC-06",
            "table": "orders",
            "type": "financial_mismatch",
            "details": "Added 10.00 to total_amount for order_id 101 to 120 (20 rows).",
        }
    )

    for name, df in dirty.items():
        df.to_csv(DIRTY_DIR / f"{name}.csv", index=False)

    manifest_path = DIRTY_DIR / "discrepancy_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    logger.info("Wrote controlled dirty CSVs and manifest to %s", DIRTY_DIR)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate RetailMart synthetic datasets.")
    parser.add_argument(
        "--include-dirty",
        action="store_true",
        help="Also generate controlled discrepancy CSVs in data_gen/output/dirty/.",
    )
    args = parser.parse_args()

    rng, fake = init_seeds(SEED)
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    customers_df = generate_customers(rng, fake)
    products_df, unit_price_cents = generate_products(rng)
    orders_df, order_items_df = generate_orders_and_items(rng, customers_df, unit_price_cents)
    payments_df = generate_payments(rng, orders_df)
    inventory_df = generate_inventory(rng)

    tables = {
        "customers": customers_df,
        "products": products_df,
        "orders": orders_df,
        "order_items": order_items_df,
        "payments": payments_df,
        "inventory": inventory_df,
    }

    total_rows = 0
    for name, df in tables.items():
        out_path = CLEAN_DIR / f"{name}.csv"
        df.to_csv(out_path, index=False)
        total_rows += len(df)
        logger.info("Saved %-12s -> %s (%d rows)", name, out_path, len(df))

    logger.info("Clean dataset generation complete. Total rows: %d", total_rows)

    if args.include_dirty:
        generate_dirty_datasets(tables)


if __name__ == "__main__":
    main()
