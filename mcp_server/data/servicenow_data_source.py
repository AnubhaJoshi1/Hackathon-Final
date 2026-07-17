"""ServiceNow REST Table API data source.

Calls the ServiceNow Table API (or the mock ServiceNow API in development)
via httpx. Uses OAuth 2.0 bearer token for authentication.
"""

import os
import logging
from typing import Any

import httpx

from mcp_server.data.data_source import DataSource, MAX_ROW_LIMIT
from mcp_server.shared.deny_list import is_table_denied
from mcp_server.shared.response import access_denied_response

logger = logging.getLogger(__name__)

# Default to mock ServiceNow API running locally
_DEFAULT_INSTANCE_URL = "http://localhost:8001"


class ServiceNowDataSource(DataSource):
    """ServiceNow Table API data source using httpx."""

    def __init__(self) -> None:
        """Initialize ServiceNow connection.

        Reads configuration from environment variables:
        - SERVICENOW_INSTANCE: Base URL (default: http://localhost:8001 for mock)
        - SERVICENOW_TOKEN: Bearer token for authentication (optional for mock)
        """
        self.base_url = os.environ.get("SERVICENOW_INSTANCE", _DEFAULT_INSTANCE_URL).rstrip("/")
        self.token = os.environ.get("SERVICENOW_TOKEN", "mock-token")
        self.client = httpx.Client(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
            },
            timeout=30.0,
        )
        logger.info(f"ServiceNow data source initialized: {self.base_url}")

    def query(
        self,
        table: str,
        filters: list[dict[str, str]] | None = None,
        fields: list[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Query ServiceNow Table API via HTTP.

        Args:
            table: ServiceNow table name.
            filters: List of {"field": str, "operator": str, "value": str}.
            fields: List of field names to return (None = all).
            limit: Max records (enforced max 100).

        Returns:
            {"result": [...], "count": int} or error dict.
        """
        # Defense-in-depth: deny-list check
        access_error = self._check_access(table)
        if access_error:
            return access_error

        # Enforce limit
        effective_limit = self._enforce_limit(limit)

        # Build query parameters (ServiceNow style)
        params: dict[str, str] = {
            "sysparm_limit": str(effective_limit),
        }

        # Build encoded query from filters
        if filters:
            encoded_query = self._build_encoded_query(filters)
            if encoded_query:
                params["sysparm_query"] = encoded_query

        # Field selection
        if fields:
            params["sysparm_fields"] = ",".join(fields)

        # Make HTTP request to ServiceNow Table API
        try:
            response = self.client.get(f"/api/now/table/{table}", params=params)

            if response.status_code == 404:
                return {
                    "error": "not_found",
                    "message": f"Table '{table}' not found in ServiceNow.",
                }

            if response.status_code == 401:
                return {
                    "error": "auth_error",
                    "message": "ServiceNow authentication failed. Check credentials.",
                }

            if response.status_code != 200:
                return {
                    "error": "api_error",
                    "message": f"ServiceNow API returned status {response.status_code}.",
                    "details": {"status_code": response.status_code},
                }

            data = response.json()
            records = data.get("result", [])
            total_count = data.get("x_total_count", len(records))

            result: dict[str, Any] = {
                "result": records,
                "count": len(records),
            }

            # Add truncation metadata if applicable
            if isinstance(total_count, str):
                total_count = int(total_count)
            if total_count > effective_limit:
                result["metadata"] = {
                    "truncated": True,
                    "total_available": total_count,
                    "returned": len(records),
                    "limit_applied": effective_limit,
                }

            return result

        except httpx.ConnectError:
            return {
                "error": "connection_error",
                "message": f"Cannot connect to ServiceNow at {self.base_url}. Is the service running?",
            }
        except httpx.TimeoutException:
            return {
                "error": "timeout",
                "message": "ServiceNow API request timed out (30s limit).",
            }
        except Exception as e:
            logger.error(f"ServiceNow query error: {e}")
            return {
                "error": "internal_error",
                "message": f"Unexpected error querying ServiceNow: {type(e).__name__}: {str(e)}",
            }

    def _build_encoded_query(self, filters: list[dict[str, str]]) -> str:
        """Convert filters list to ServiceNow encoded query string.

        ServiceNow format: field=value^field2LIKEvalue2^field3INval1,val2

        Args:
            filters: List of {"field": str, "operator": str, "value": str}.

        Returns:
            Encoded query string for sysparm_query parameter.
        """
        parts = []
        for f in filters:
            field = f.get("field", "")
            operator = f.get("operator", "=").upper()
            value = f.get("value", "")

            # Map our operators to ServiceNow encoded query operators
            match operator:
                case "=" | "EQUALS":
                    parts.append(f"{field}={value}")
                case "!=" | "NOT EQUALS":
                    parts.append(f"{field}!={value}")
                case "LIKE" | "CONTAINS":
                    parts.append(f"{field}LIKE{value}")
                case ">" | "GREATER THAN":
                    parts.append(f"{field}>{value}")
                case "<" | "LESS THAN":
                    parts.append(f"{field}<{value}")
                case ">=" | "GREATER THAN OR EQUALS":
                    parts.append(f"{field}>={value}")
                case "<=" | "LESS THAN OR EQUALS":
                    parts.append(f"{field}<={value}")
                case "IN":
                    parts.append(f"{field}IN{value}")
                case _:
                    parts.append(f"{field}={value}")

        return "^".join(parts)
