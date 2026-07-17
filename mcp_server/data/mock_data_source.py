"""Mock data source implementation.

Loads JSON files into memory at initialization and implements
filtering logic to simulate ServiceNow Table API queries.
"""

import json
from pathlib import Path
from typing import Any

from mcp_server.data.data_source import DataSource, MAX_ROW_LIMIT

# Path to mock data directory
_MOCK_DATA_DIR = Path(__file__).parent.parent / "mock_data"


class MockDataSource(DataSource):
    """In-memory mock data source backed by JSON files."""

    def __init__(self) -> None:
        """Load all mock data JSON files into memory."""
        self._data: dict[str, list[dict[str, Any]]] = {}
        self._load_all_data()

    def _load_all_data(self) -> None:
        """Load all JSON files from mock_data directory."""
        if not _MOCK_DATA_DIR.exists():
            return

        for json_file in _MOCK_DATA_DIR.glob("*.json"):
            table_name = json_file.stem  # filename without .json
            with open(json_file, "r") as f:
                data = json.load(f)
                if "result" in data and isinstance(data["result"], list):
                    self._data[table_name] = data["result"]

    def get_available_tables(self) -> list[str]:
        """Get list of tables that have mock data loaded.

        Returns:
            List of table names with available data.
        """
        return list(self._data.keys())

    def query(
        self,
        table: str,
        filters: list[dict[str, str]] | None = None,
        fields: list[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Query mock data with filtering support.

        Args:
            table: Table name (must match a loaded JSON file stem).
            filters: List of {"field": str, "operator": str, "value": str}.
            fields: List of field names to include in results (None = all).
            limit: Max records to return.

        Returns:
            {"result": [...], "count": int} or error dict.
        """
        # Defense-in-depth: deny-list check at data layer
        access_error = self._check_access(table)
        if access_error:
            return access_error

        # Check if table has data
        records = self._data.get(table)
        if records is None:
            return {
                "error": "not_found",
                "message": f"Table '{table}' not found in mock data.",
                "details": {"available_tables": self.get_available_tables()},
            }

        # Apply filters
        if filters:
            records = self._apply_filters(records, filters)

        # Enforce limit
        effective_limit = self._enforce_limit(limit)
        total_count = len(records)
        records = records[:effective_limit]

        # Apply field selection
        if fields:
            records = self._select_fields(records, fields)

        result: dict[str, Any] = {
            "result": records,
            "count": len(records),
        }

        # Add warning if results were truncated
        if total_count > effective_limit:
            result["metadata"] = {
                "truncated": True,
                "total_available": total_count,
                "returned": len(records),
                "limit_applied": effective_limit,
            }

        return result

    def _apply_filters(
        self, records: list[dict[str, Any]], filters: list[dict[str, str]]
    ) -> list[dict[str, Any]]:
        """Apply filters to a list of records.

        Args:
            records: The records to filter.
            filters: List of filter dicts with field, operator, value.

        Returns:
            Filtered list of records.
        """
        result = records
        for f in filters:
            field = f.get("field", "")
            operator = f.get("operator", "=").upper()
            value = f.get("value", "")
            result = [r for r in result if self._matches(r, field, operator, value)]
        return result

    def _matches(
        self, record: dict[str, Any], field: str, operator: str, value: str
    ) -> bool:
        """Check if a record matches a single filter condition.

        Args:
            record: The record dict.
            field: Field name to check.
            operator: Comparison operator.
            value: Value to compare against.

        Returns:
            True if the record matches the condition.
        """
        record_value = record.get(field)
        if record_value is None:
            return operator == "!="

        # Convert to string for comparison (ServiceNow style)
        record_str = str(record_value).lower()
        value_str = str(value).lower()

        match operator:
            case "=" | "EQUALS":
                return record_str == value_str
            case "!=" | "NOT EQUALS":
                return record_str != value_str
            case "LIKE" | "CONTAINS":
                return value_str in record_str
            case ">" | "GREATER THAN":
                return self._compare_numeric_or_string(record_value, value) > 0
            case "<" | "LESS THAN":
                return self._compare_numeric_or_string(record_value, value) < 0
            case ">=" | "GREATER THAN OR EQUALS":
                return self._compare_numeric_or_string(record_value, value) >= 0
            case "<=" | "LESS THAN OR EQUALS":
                return self._compare_numeric_or_string(record_value, value) <= 0
            case "IN":
                # Value is comma-separated list
                allowed = [v.strip().lower() for v in value.split(",")]
                return record_str in allowed
            case _:
                # Unknown operator — default to equality
                return record_str == value_str

    def _compare_numeric_or_string(self, record_value: Any, filter_value: str) -> int:
        """Compare values numerically if possible, otherwise as strings.

        Args:
            record_value: The value from the record.
            filter_value: The value from the filter.

        Returns:
            Negative if record < filter, 0 if equal, positive if record > filter.
        """
        try:
            num_record = float(record_value)
            num_filter = float(filter_value)
            if num_record < num_filter:
                return -1
            elif num_record > num_filter:
                return 1
            return 0
        except (ValueError, TypeError):
            # Fall back to string comparison
            str_record = str(record_value).lower()
            str_filter = str(filter_value).lower()
            if str_record < str_filter:
                return -1
            elif str_record > str_filter:
                return 1
            return 0

    def _select_fields(
        self, records: list[dict[str, Any]], fields: list[str]
    ) -> list[dict[str, Any]]:
        """Select only specified fields from records.

        Args:
            records: The records to project.
            fields: Field names to include.

        Returns:
            Records with only the specified fields.
        """
        return [
            {k: v for k, v in record.items() if k in fields}
            for record in records
        ]
