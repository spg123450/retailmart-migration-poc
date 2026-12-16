"""
Common Metadata Model
Platform-agnostic canonical schemas shared across connectors, normalizer,
BigQuery repository loader, and FastAPI metadata endpoints.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SourceSystem(str, Enum):
    """Supported warehouse platforms (extend here for Redshift, Databricks, etc.)."""

    SNOWFLAKE = "snowflake"
    BIGQUERY = "bigquery"


class RunStatus(str, Enum):
    """Lifecycle states for a metadata extraction run."""

    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


class NormalizedTypeFamily(str, Enum):
    """
    Standardized high-level type families.
    Preserves broad classification only; downstream Schema Validator
    decides exact cross-platform compatibility (e.g., NUMBER(38,0) vs INT64).
    """

    INTEGER = "INTEGER"
    DECIMAL = "DECIMAL"
    FLOAT = "FLOAT"
    STRING = "STRING"
    BOOLEAN = "BOOLEAN"
    DATE = "DATE"
    DATETIME = "DATETIME"
    TIMESTAMP = "TIMESTAMP"
    TIME = "TIME"
    BINARY = "BINARY"
    COMPLEX = "COMPLEX"
    UNKNOWN = "UNKNOWN"


class ExtractionRun(BaseModel):
    """Tracks a single traceable metadata extraction execution."""

    model_config = ConfigDict(use_enum_values=True)

    run_id: str = Field(..., min_length=1, description="Unique identifier for this extraction run.")
    source_system: SourceSystem
    extraction_started_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    extraction_completed_at: Optional[datetime] = None
    status: RunStatus = RunStatus.RUNNING
    object_count: int = Field(default=0, ge=0)
    error_message: Optional[str] = None


class DatabaseMetadata(BaseModel):
    """Normalized database (Snowflake) or project (BigQuery) metadata."""

    model_config = ConfigDict(use_enum_values=True)

    extraction_run_id: str = Field(..., min_length=1)
    source_system: SourceSystem
    database_name: str = Field(..., min_length=1)
    description: Optional[str] = None
    created_at: Optional[datetime] = None


class SchemaMetadata(BaseModel):
    """Normalized schema (Snowflake) or dataset (BigQuery) metadata."""

    model_config = ConfigDict(use_enum_values=True)

    extraction_run_id: str = Field(..., min_length=1)
    source_system: SourceSystem
    database_name: str = Field(..., min_length=1)
    schema_name: str = Field(..., min_length=1)
    description: Optional[str] = None
    created_at: Optional[datetime] = None


class TableMetadata(BaseModel):
    """Normalized table or view metadata."""

    model_config = ConfigDict(use_enum_values=True)

    extraction_run_id: str = Field(..., min_length=1)
    source_system: SourceSystem
    database_name: str = Field(..., min_length=1)
    schema_name: str = Field(..., min_length=1)
    table_name: str = Field(..., min_length=1)
    normalized_table_name: str = Field(
        ...,
        min_length=1,
        description="Lowercase standardized table name for cross-platform lookup.",
    )
    table_type: str = Field(..., min_length=1, description="e.g., BASE TABLE, VIEW")
    description: Optional[str] = None
    created_at: Optional[datetime] = None


class ColumnMetadata(BaseModel):
    """Normalized column metadata preserving original source type details."""

    model_config = ConfigDict(use_enum_values=True)

    extraction_run_id: str = Field(..., min_length=1)
    source_system: SourceSystem
    database_name: str = Field(..., min_length=1)
    schema_name: str = Field(..., min_length=1)
    table_name: str = Field(..., min_length=1)
    normalized_table_name: str = Field(..., min_length=1)
    column_name: str = Field(..., min_length=1)
    normalized_column_name: str = Field(..., min_length=1)
    ordinal_position: int = Field(..., ge=1)
    source_data_type: str = Field(
        ...,
        min_length=1,
        description="Original unmodified warehouse data type (e.g., NUMBER(18,0), INT64).",
    )
    normalized_type_family: NormalizedTypeFamily
    numeric_precision: Optional[int] = Field(default=None, ge=0)
    numeric_scale: Optional[int] = Field(default=None, ge=0)
    character_max_length: Optional[int] = Field(default=None, ge=0)
    is_nullable: bool
    description: Optional[str] = None


class NormalizedMetadataBundle(BaseModel):
    """Complete output package produced by the normalizer for one extraction run."""

    run: ExtractionRun
    databases: list[DatabaseMetadata] = Field(default_factory=list)
    schemas: list[SchemaMetadata] = Field(default_factory=list)
    tables: list[TableMetadata] = Field(default_factory=list)
    columns: list[ColumnMetadata] = Field(default_factory=list)
