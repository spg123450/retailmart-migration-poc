"""Offline verification checks for MetadataNormalizer."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from connectors.models import NormalizedTypeFamily
from normalizer.metadata_normalizer import MetadataNormalizer


def test_snowflake_and_bigquery_normalization() -> None:
    normalizer = MetadataNormalizer()

    # 1. Realistic Snowflake INFORMATION_SCHEMA payload
    raw_snowflake = {
        "source_system": "snowflake",
        "tables": [
            {
                "TABLE_CATALOG": "RETAILMART_DB",
                "TABLE_SCHEMA": "RETAIL",
                "TABLE_NAME": "ORDERS",
                "TABLE_TYPE": "BASE TABLE",
                "COMMENT": "Customer order headers",
                "CREATED": "2026-12-01T10:00:00Z",
            }
        ],
        "columns": [
            {
                "TABLE_CATALOG": "RETAILMART_DB",
                "TABLE_SCHEMA": "RETAIL",
                "TABLE_NAME": "ORDERS",
                "COLUMN_NAME": "ORDER_ID",
                "ORDINAL_POSITION": 1,
                "DATA_TYPE": "NUMBER",
                "NUMERIC_PRECISION": 18,
                "NUMERIC_SCALE": 0,
                "IS_NULLABLE": "NO",
                "COMMENT": "Primary key",
            },
            {
                "TABLE_CATALOG": "RETAILMART_DB",
                "TABLE_SCHEMA": "RETAIL",
                "TABLE_NAME": "ORDERS",
                "COLUMN_NAME": "ORDER_DATE",
                "ORDINAL_POSITION": 2,
                "DATA_TYPE": "TIMESTAMP_NTZ",
                "IS_NULLABLE": "NO",
            },
            {
                "TABLE_CATALOG": "RETAILMART_DB",
                "TABLE_SCHEMA": "RETAIL",
                "TABLE_NAME": "ORDERS",
                "COLUMN_NAME": "TOTAL_AMOUNT",
                "ORDINAL_POSITION": 3,
                "DATA_TYPE": "NUMBER",
                "NUMERIC_PRECISION": 12,
                "NUMERIC_SCALE": 2,
                "IS_NULLABLE": "NO",
            },
            {
                "TABLE_CATALOG": "RETAILMART_DB",
                "TABLE_SCHEMA": "RETAIL",
                "TABLE_NAME": "ORDERS",
                "COLUMN_NAME": "PAYMENT_METHOD",
                "ORDINAL_POSITION": 4,
                "DATA_TYPE": "VARCHAR",
                "CHARACTER_MAXIMUM_LENGTH": 30,
                "IS_NULLABLE": "YES",
            },
        ],
    }

    sf_bundle = normalizer.normalize(raw_snowflake, run_id="run_sf_test_001")
    assert sf_bundle.run.object_count == 1
    assert sf_bundle.tables[0].table_name == "ORDERS"
    assert sf_bundle.tables[0].normalized_table_name == "orders"

    sf_cols = {c.normalized_column_name: c for c in sf_bundle.columns}
    assert sf_cols["order_id"].source_data_type == "NUMBER(18,0)"
    assert sf_cols["order_id"].normalized_type_family == NormalizedTypeFamily.INTEGER
    assert sf_cols["order_id"].is_nullable is False

    assert sf_cols["order_date"].normalized_type_family == NormalizedTypeFamily.DATETIME
    assert sf_cols["total_amount"].source_data_type == "NUMBER(12,2)"
    assert sf_cols["total_amount"].normalized_type_family == NormalizedTypeFamily.DECIMAL
    assert sf_cols["payment_method"].normalized_type_family == NormalizedTypeFamily.STRING
    assert sf_cols["payment_method"].character_max_length == 30
    assert sf_cols["payment_method"].is_nullable is True

    # 2. Realistic BigQuery INFORMATION_SCHEMA payload
    raw_bigquery = {
        "source_system": "bigquery",
        "tables": [
            {
                "table_catalog": "retailmart-poc-dev",
                "table_schema": "retailmart_dw",
                "table_name": "orders",
                "table_type": "BASE TABLE",
                "creation_time": "2026-12-01T10:05:00Z",
            }
        ],
        "columns": [
            {
                "table_catalog": "retailmart-poc-dev",
                "table_schema": "retailmart_dw",
                "table_name": "orders",
                "column_name": "order_id",
                "ordinal_position": 1,
                "data_type": "INT64",
                "is_nullable": "NO",
            },
            {
                "table_catalog": "retailmart-poc-dev",
                "table_schema": "retailmart_dw",
                "table_name": "orders",
                "column_name": "order_date",
                "ordinal_position": 2,
                "data_type": "DATETIME",
                "is_nullable": "NO",
            },
            {
                "table_catalog": "retailmart-poc-dev",
                "table_schema": "retailmart_dw",
                "table_name": "orders",
                "column_name": "total_amount",
                "ordinal_position": 3,
                "data_type": "NUMERIC",
                "is_nullable": "NO",
            },
            {
                "table_catalog": "retailmart-poc-dev",
                "table_schema": "retailmart_dw",
                "table_name": "orders",
                "column_name": "payment_method",
                "ordinal_position": 4,
                "data_type": "STRING",
                "is_nullable": "YES",
            },
        ],
    }

    bq_bundle = normalizer.normalize(raw_bigquery, run_id="run_bq_test_001")
    bq_cols = {c.normalized_column_name: c for c in bq_bundle.columns}

    # Verify cross-platform alignment on normalized_type_family while source types stay distinct
    for col_name in ["order_id", "order_date", "total_amount", "payment_method"]:
        assert sf_cols[col_name].normalized_type_family == bq_cols[col_name].normalized_type_family
    assert sf_cols["order_id"].source_data_type != bq_cols["order_id"].source_data_type

    print("ALL NORMALIZER CHECKS PASSED!")
    print("\nNormalized Snowflake vs BigQuery Type Alignment (ORDERS):")
    for col_name in ["order_id", "order_date", "total_amount", "payment_method"]:
        sf_c = sf_cols[col_name]
        bq_c = bq_cols[col_name]
        print(
            f"  {col_name:<15} | SF: {sf_c.source_data_type:<14} | BQ: {bq_c.source_data_type:<10} | Family: {sf_c.normalized_type_family}"
        )


if __name__ == "__main__":
    test_snowflake_and_bigquery_normalization()
