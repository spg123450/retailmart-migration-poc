"""Verification checks for the Common Metadata Model."""

import sys
from pathlib import Path

from pydantic import ValidationError

# Ensure project root is on sys.path when run directly from terminal
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from connectors.models import (
    ColumnMetadata,
    ExtractionRun,
    NormalizedMetadataBundle,
    NormalizedTypeFamily,
    RunStatus,
    SourceSystem,
    TableMetadata,
)


def test_models() -> None:
    run = ExtractionRun(
        run_id="run_001",
        source_system=SourceSystem.SNOWFLAKE,
        status=RunStatus.SUCCESS,
        object_count=1,
    )

    table = TableMetadata(
        extraction_run_id=run.run_id,
        source_system=SourceSystem.SNOWFLAKE,
        database_name="RETAILMART_DB",
        schema_name="RETAIL",
        table_name="ORDERS",
        normalized_table_name="orders",
        table_type="BASE TABLE",
        description="Customer orders header table",
    )

    col = ColumnMetadata(
        extraction_run_id=run.run_id,
        source_system=SourceSystem.SNOWFLAKE,
        database_name="RETAILMART_DB",
        schema_name="RETAIL",
        table_name="ORDERS",
        normalized_table_name="orders",
        column_name="ORDER_ID",
        normalized_column_name="order_id",
        ordinal_position=1,
        source_data_type="NUMBER(18,0)",
        normalized_type_family=NormalizedTypeFamily.INTEGER,
        numeric_precision=18,
        numeric_scale=0,
        is_nullable=False,
    )

    bundle = NormalizedMetadataBundle(run=run, tables=[table], columns=[col])
    serialized = bundle.model_dump_json(indent=2)
    assert '"source_data_type": "NUMBER(18,0)"' in serialized
    assert '"normalized_type_family": "INTEGER"' in serialized

    # Verify invalid ordinal_position (0) is rejected by Pydantic
    try:
        ColumnMetadata(
            extraction_run_id="run_001",
            source_system=SourceSystem.BIGQUERY,
            database_name="my-gcp-project",
            schema_name="retailmart_dw",
            table_name="orders",
            normalized_table_name="orders",
            column_name="order_id",
            normalized_column_name="order_id",
            ordinal_position=0,
            source_data_type="INT64",
            normalized_type_family=NormalizedTypeFamily.INTEGER,
            is_nullable=False,
        )
        raise AssertionError("Expected ValidationError for ordinal_position=0")
    except ValidationError:
        pass

    print("ALL MODEL CHECKS PASSED!")
    print("\nSample Serialized ColumnMetadata JSON:")
    print(col.model_dump_json(indent=2))


if __name__ == "__main__":
    test_models()
