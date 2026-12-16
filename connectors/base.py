"""
Abstract Base Connector Interface 
Enforces a consistent contract across Snowflake, BigQuery, and any future
source connectors (Redshift, Databricks, Teradata).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseMetadataConnector(ABC):
    """
    Base interface for all metadata connectors.
    Architectural rule: Connectors ONLY extract raw metadata. They do not
    normalize types or run migration validation logic.
    """

    source_system: str

    @abstractmethod
    def connect(self) -> None:
        """Establish an authenticated connection to the metadata source."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close the connection cleanly."""

    @abstractmethod
    def extract_tables(self) -> list[dict[str, Any]]:
        """Extract raw table-level metadata records."""

    @abstractmethod
    def extract_columns(self) -> list[dict[str, Any]]:
        """Extract raw column-level metadata records."""

    def extract_all(self) -> dict[str, Any]:
        """Template method: connect, extract tables and columns, and disconnect safely."""
        self.connect()
        try:
            tables = self.extract_tables()
            columns = self.extract_columns()
            return {
                "source_system": self.source_system,
                "tables": tables,
                "columns": columns,
            }
        finally:
            self.disconnect()
