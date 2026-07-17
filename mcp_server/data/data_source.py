"""Data source abstraction layer.

Defines the abstract DataSource interface and factory function
for switching between mock and live ServiceNow backends.
"""

import os
from abc import ABC, abstractmethod
from typing import Any

from mcp_server.shared.deny_list import is_table_denied
from mcp_server.shared.response import access_denied_response

# Maximum rows any query can return
MAX_ROW_LIMIT = 100


class DataSource(ABC):
    """Abstract base class for CMDB data sources."""

    @abstractmethod
    def query(
        self,
        table: str,
        filters: list[dict[str, str]] | None = None,
        fields: list[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Query a CMDB table.

        Args:
            table: ServiceNow table name.
            filters: List of {"field": str, "operator": str, "value": str}.
            fields: List of field names to return (None = all fields).
            limit: Max records to return (enforced max 100).

        Returns:
            {"result": [...records...], "count": int} on success,
            or an error dict if access is denied.
        """
        ...

    def _check_access(self, table: str) -> dict[str, Any] | None:
        """Defense-in-depth: check deny-list at the data layer.

        Args:
            table: Table name to check.

        Returns:
            None if access is allowed, or an error response dict if denied.
        """
        if is_table_denied(table):
            return access_denied_response(table)
        return None

    def _enforce_limit(self, limit: int) -> int:
        """Enforce maximum row limit.

        Args:
            limit: Requested limit.

        Returns:
            The effective limit (capped at MAX_ROW_LIMIT).
        """
        if limit <= 0:
            return 20
        return min(limit, MAX_ROW_LIMIT)


def get_data_source(source_type: str | None = None) -> "DataSource":
    """Factory function to create the appropriate data source.

    Args:
        source_type: Either "mock" or "live". If None, reads from
                     DATA_SOURCE environment variable (defaults to "mock").

    Returns:
        A DataSource instance.

    Raises:
        ValueError: If source_type is not recognized.
    """
    if source_type is None:
        source_type = os.environ.get("DATA_SOURCE", "mock")

    source_type = source_type.lower().strip()

    if source_type == "mock":
        from mcp_server.data.mock_data_source import MockDataSource
        return MockDataSource()
    elif source_type == "live":
        from mcp_server.data.servicenow_data_source import ServiceNowDataSource
        return ServiceNowDataSource()
    else:
        raise ValueError(
            f"Unknown data source type: '{source_type}'. Expected 'mock' or 'live'."
        )
