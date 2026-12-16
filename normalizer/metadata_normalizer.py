"""
Metadata Normalization Layer
Transforms raw Snowflake and BigQuery catalog metadata into the canonical
Common Metadata Model (NormalizedMetadataBundle) without discarding
platform-specific identifiers, precision/scale, or original data types.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from connectors.models import (
    ColumnMetadata,
    DatabaseMetadata,
    ExtractionRun,
    NormalizedMetadataBundle,
    NormalizedTypeFamily,
    RunStatus,
    SchemaMetadata,
    SourceSystem,
    TableMetadata,
)

logger = logging.getLogger(__name__)

# Matches base type and optional parenthesized or angle-bracket parameters
_TYPE_PATTERN = re.compile(r"^\s*([A-Za-z0-9_]+)\s*(?:\(([^)]+)\)|<.*>)?\s*$")


def _get_field(record: dict[str, Any], *keys: str, default: Any = None) -> Any:
    """Case-insensitive dictionary lookup supporting UPPERCASE and lowercase keys."""
    for key in keys:
        if key in record and record[key] is not None:
            return record[key]
    lower_map = {k.lower(): v for k, v in record.items()}
    for key in keys:
        val = lower_map.get(key.lower())
        if val is not None:
            return val
    return default


def _to_optional_int(raw_value: Any) -> Optional[int]:
    """Safely convert numeric metadata values (int, Decimal, float, str) to int."""
    if raw_value is None:
        return None
    return int(float(raw_value))


def _parse_nullable(raw_value: Any) -> bool:
    """Convert warehouse nullability flags ('YES'/'NO', 'NULLABLE'/'REQUIRED', bool) to bool."""
    if isinstance(raw_value, bool):
        return raw_value
    if raw_value is None:
        return True
    normalized = str(raw_value).strip().upper()
    if normalized in {"YES", "Y", "TRUE", "1", "NULLABLE"}:
        return True
    if normalized in {"NO", "N", "FALSE", "0", "REQUIRED", "NOT NULL"}:
        return False
    raise ValueError(f"Unrecognized nullability value: {raw_value!r}")


def _parse_timestamp(raw_value: Any) -> Optional[datetime]:
    """Parse datetime objects or ISO timestamp strings safely."""
    if raw_value is None:
        return None
    if isinstance(raw_value, datetime):
        return raw_value if raw_value.tzinfo else raw_value.replace(tzinfo=timezone.utc)
    if isinstance(raw_value, str) and raw_value.strip():
        cleaned = raw_value.strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(cleaned)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


class MetadataNormalizer:
    """Converts raw connector payloads into canonical NormalizedMetadataBundle objects."""

    def classify_type(
        self,
        source_system: SourceSystem,
        raw_data_type: str,
        explicit_precision: Optional[int] = None,
        explicit_scale: Optional[int] = None,
        explicit_max_length: Optional[int] = None,
    ) -> tuple[str, NormalizedTypeFamily, Optional[int], Optional[int], Optional[int]]:
        """
        Classify a platform-specific data type into a broad NormalizedTypeFamily
        while preserving the original source type string and numeric/string bounds.

        Returns:
          (formatted_source_type, normalized_type_family, precision, scale, max_length)
        """
        raw_clean = raw_data_type.strip()
        upper_raw = raw_clean.upper()

        # Complex/nested types (BigQuery ARRAY/STRUCT, Snowflake VARIANT/OBJECT/ARRAY)
        if upper_raw.startswith(("ARRAY", "STRUCT", "RECORD")) or upper_raw in {
            "VARIANT",
            "OBJECT",
            "JSON",
            "GEOGRAPHY",
            "GEOMETRY",
        }:
            return raw_clean, NormalizedTypeFamily.COMPLEX, None, None, None

        match = _TYPE_PATTERN.match(raw_clean)
        base_type = match.group(1).upper() if match else upper_raw
        type_args = match.group(2) if match else None

        precision = explicit_precision
        scale = explicit_scale
        max_length = explicit_max_length

        # Parse inline type parameters such as NUMBER(18,0) or VARCHAR(255)
        if type_args:
            parts = [p.strip() for p in type_args.split(",")]
            if base_type in {"NUMBER", "DECIMAL", "NUMERIC", "BIGNUMERIC", "BIGDECIMAL"}:
                if precision is None and len(parts) >= 1 and parts[0].isdigit():
                    precision = int(parts[0])
                if scale is None and len(parts) >= 2 and parts[1].isdigit():
                    scale = int(parts[1])
            elif base_type in {
                "VARCHAR",
                "CHAR",
                "CHARACTER",
                "STRING",
                "NVARCHAR",
                "NCHAR",
                "BINARY",
                "VARBINARY",
                "BYTES",
            }:
                if max_length is None and len(parts) >= 1 and parts[0].isdigit():
                    max_length = int(parts[0])

        # Reconstruct NUMBER(p,s) when Snowflake returns DATA_TYPE='NUMBER' with separate precision/scale
        formatted_source_type = raw_clean
        if (
            source_system == SourceSystem.SNOWFLAKE
            and base_type in {"NUMBER", "DECIMAL", "NUMERIC"}
            and "(" not in raw_clean
            and precision is not None
        ):
            resolved_scale = scale if scale is not None else 0
            formatted_source_type = f"{base_type}({precision},{resolved_scale})"

        # Map base type to NormalizedTypeFamily
        if base_type in {"INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT", "BYTEINT", "INT64"}:
            family = NormalizedTypeFamily.INTEGER
        elif base_type in {"NUMBER", "DECIMAL", "NUMERIC", "BIGNUMERIC", "BIGDECIMAL"}:
            # Snowflake stores integer columns as NUMBER(p, 0)
            if (
                source_system == SourceSystem.SNOWFLAKE
                and (scale == 0 or scale is None)
                and precision is not None
            ):
                family = NormalizedTypeFamily.INTEGER
            else:
                family = NormalizedTypeFamily.DECIMAL
        elif base_type in {"FLOAT", "FLOAT4", "FLOAT8", "FLOAT64", "DOUBLE", "DOUBLE PRECISION", "REAL"}:
            family = NormalizedTypeFamily.FLOAT
        elif base_type in {"VARCHAR", "CHAR", "CHARACTER", "STRING", "TEXT", "NVARCHAR", "NCHAR"}:
            family = NormalizedTypeFamily.STRING
        elif base_type in {"BOOLEAN", "BOOL"}:
            family = NormalizedTypeFamily.BOOLEAN
        elif base_type == "DATE":
            family = NormalizedTypeFamily.DATE
        elif base_type in {"DATETIME", "TIMESTAMP_NTZ"}:
            family = NormalizedTypeFamily.DATETIME
        elif base_type in {"TIMESTAMP", "TIMESTAMP_LTZ", "TIMESTAMP_TZ"}:
            family = NormalizedTypeFamily.TIMESTAMP
        elif base_type == "TIME":
            family = NormalizedTypeFamily.TIME
        elif base_type in {"BINARY", "VARBINARY", "BYTES"}:
            family = NormalizedTypeFamily.BINARY
        else:
            logger.warning("Unmapped data type %r for %s; classifying as UNKNOWN", raw_clean, source_system.value)
            family = NormalizedTypeFamily.UNKNOWN

        return formatted_source_type, family, precision, scale, max_length

    def normalize(
        self,
        raw_payload: dict[str, Any],
        run_id: Optional[str] = None,
        started_at: Optional[datetime] = None,
    ) -> NormalizedMetadataBundle:
        """
        Normalize raw connector output dictionary containing:
          {
            "source_system": "snowflake" | "bigquery",
            "tables": [...],
            "columns": [...]
          }
        """
        raw_system = str(_get_field(raw_payload, "source_system")).strip().lower()
        source_system = SourceSystem(raw_system)

        start_ts = started_at or datetime.now(timezone.utc)
        resolved_run_id = run_id or f"run_{source_system.value}_{start_ts.strftime('%Y%m%dT%H%M%SZ')}"

        raw_tables: list[dict[str, Any]] = raw_payload.get("tables", [])
        raw_columns: list[dict[str, Any]] = raw_payload.get("columns", [])

        seen_databases: dict[str, DatabaseMetadata] = {}
        seen_schemas: dict[tuple[str, str], SchemaMetadata] = {}
        normalized_tables: list[TableMetadata] = []
        normalized_columns: list[ColumnMetadata] = []

        for row in raw_tables:
            db_name = str(_get_field(row, "database_name", "table_catalog", "project_id"))
            schema_name = str(_get_field(row, "schema_name", "table_schema", "dataset_id"))
            table_name = str(_get_field(row, "table_name"))
            table_type = str(_get_field(row, "table_type", default="BASE TABLE")).upper()
            description = _get_field(row, "description", "comment")
            created_at = _parse_timestamp(_get_field(row, "created_at", "created", "creation_time"))

            if db_name not in seen_databases:
                seen_databases[db_name] = DatabaseMetadata(
                    extraction_run_id=resolved_run_id,
                    source_system=source_system,
                    database_name=db_name,
                )

            if (db_name, schema_name) not in seen_schemas:
                seen_schemas[(db_name, schema_name)] = SchemaMetadata(
                    extraction_run_id=resolved_run_id,
                    source_system=source_system,
                    database_name=db_name,
                    schema_name=schema_name,
                )

            normalized_tables.append(
                TableMetadata(
                    extraction_run_id=resolved_run_id,
                    source_system=source_system,
                    database_name=db_name,
                    schema_name=schema_name,
                    table_name=table_name,
                    normalized_table_name=table_name.lower(),
                    table_type=table_type,
                    description=description,
                    created_at=created_at,
                )
            )

        for row in raw_columns:
            db_name = str(_get_field(row, "database_name", "table_catalog", "project_id"))
            schema_name = str(_get_field(row, "schema_name", "table_schema", "dataset_id"))
            table_name = str(_get_field(row, "table_name"))
            column_name = str(_get_field(row, "column_name"))
            ordinal_pos = int(_get_field(row, "ordinal_position"))
            raw_dtype = str(_get_field(row, "source_data_type", "data_type"))

            explicit_prec = _to_optional_int(_get_field(row, "numeric_precision"))
            explicit_scale = _to_optional_int(_get_field(row, "numeric_scale"))
            explicit_len = _to_optional_int(
                _get_field(row, "character_maximum_length", "character_max_length")
            )

            formatted_type, type_family, precision, scale, max_len = self.classify_type(
                source_system=source_system,
                raw_data_type=raw_dtype,
                explicit_precision=explicit_prec,
                explicit_scale=explicit_scale,
                explicit_max_length=explicit_len,
            )

            is_nullable = _parse_nullable(_get_field(row, "is_nullable"))
            description = _get_field(row, "description", "comment")

            normalized_columns.append(
                ColumnMetadata(
                    extraction_run_id=resolved_run_id,
                    source_system=source_system,
                    database_name=db_name,
                    schema_name=schema_name,
                    table_name=table_name,
                    normalized_table_name=table_name.lower(),
                    column_name=column_name,
                    normalized_column_name=column_name.lower(),
                    ordinal_position=ordinal_pos,
                    source_data_type=formatted_type,
                    normalized_type_family=type_family,
                    numeric_precision=precision,
                    numeric_scale=scale,
                    character_max_length=max_len,
                    is_nullable=is_nullable,
                    description=description,
                )
            )

        completed_ts = datetime.now(timezone.utc)
        run = ExtractionRun(
            run_id=resolved_run_id,
            source_system=source_system,
            extraction_started_at=start_ts,
            extraction_completed_at=completed_ts,
            status=RunStatus.SUCCESS,
            object_count=len(normalized_tables),
        )

        logger.info(
            "Normalized %s run %s: %d tables, %d columns",
            source_system.value,
            resolved_run_id,
            len(normalized_tables),
            len(normalized_columns),
        )

        return NormalizedMetadataBundle(
            run=run,
            databases=list(seen_databases.values()),
            schemas=list(seen_schemas.values()),
            tables=normalized_tables,
            columns=normalized_columns,
        )
