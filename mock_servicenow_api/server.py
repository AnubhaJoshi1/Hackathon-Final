"""Mock ServiceNow REST Table API.

Mimics ServiceNow's Table API (GET /api/now/table/{table_name}) using
the existing mock JSON data. Supports sysparm_query, sysparm_fields,
sysparm_limit — the same parameters the real ServiceNow API accepts.

Run with: python mock_servicenow_api/server.py
Endpoint: http://localhost:8001/api/now/table/{table_name}
"""

import json
import logging
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Load mock data
MOCK_DATA_DIR = Path(__file__).parent.parent / "mcp_server" / "mock_data"
_data: dict[str, list[dict[str, Any]]] = {}


def _load_data() -> None:
    """Load all mock JSON files into memory."""
    for json_file in MOCK_DATA_DIR.glob("*.json"):
        table_name = json_file.stem
        with open(json_file, "r") as f:
            data = json.load(f)
            if "result" in data:
                _data[table_name] = data["result"]
    logger.info(f"Loaded {len(_data)} tables: {list(_data.keys())}")


_load_data()

# FastAPI app
app = FastAPI(
    title="Mock ServiceNow API",
    description="Mimics ServiceNow REST Table API for prototype testing",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/now/table/{table_name}")
async def get_table(
    table_name: str,
    sysparm_query: str = Query(default="", description="ServiceNow encoded query string"),
    sysparm_fields: str = Query(default="", description="Comma-separated list of fields to return"),
    sysparm_limit: int = Query(default=20, description="Maximum records to return", ge=1, le=100),
    sysparm_offset: int = Query(default=0, description="Starting record index", ge=0),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """ServiceNow Table API — GET records from a table.

    Mimics: GET https://instance.service-now.com/api/now/table/{table_name}
    """
    # Validate auth header (accept any Bearer token for mock)
    if authorization and not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")

    # Check if table exists
    if table_name not in _data:
        raise HTTPException(
            status_code=404,
            detail=f"Table '{table_name}' not found. Available: {list(_data.keys())}",
        )

    records = _data[table_name]

    # Apply sysparm_query filters
    if sysparm_query:
        records = _apply_encoded_query(records, sysparm_query)

    # Apply pagination
    total_count = len(records)
    records = records[sysparm_offset:sysparm_offset + sysparm_limit]

    # Apply field selection
    if sysparm_fields:
        fields = [f.strip() for f in sysparm_fields.split(",") if f.strip()]
        records = [{k: v for k, v in r.items() if k in fields} for r in records]

    # Return in ServiceNow response format
    return {
        "result": records,
        "x_total_count": total_count,
        "headers": {
            "x-total-count": str(total_count),
        },
    }


@app.get("/api/now/stats/{table_name}")
async def get_table_stats(
    table_name: str,
    sysparm_query: str = Query(default=""),
    sysparm_count: bool = Query(default=True),
) -> dict[str, Any]:
    """ServiceNow Aggregate API — get record count."""
    if table_name not in _data:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' not found")

    records = _data[table_name]
    if sysparm_query:
        records = _apply_encoded_query(records, sysparm_query)

    return {
        "result": {
            "stats": {
                "count": str(len(records)),
            }
        }
    }


@app.get("/health")
async def health():
    """Health check."""
    return {
        "status": "healthy",
        "service": "Mock ServiceNow API",
        "tables_loaded": len(_data),
        "total_records": sum(len(v) for v in _data.values()),
    }


@app.get("/api/now/table")
async def list_tables():
    """List available tables (not a real ServiceNow endpoint — helper for testing)."""
    return {
        "result": [
            {"name": table, "record_count": len(records)}
            for table, records in _data.items()
        ]
    }


def _apply_encoded_query(
    records: list[dict[str, Any]], query_string: str
) -> list[dict[str, Any]]:
    """Parse and apply a ServiceNow encoded query string.

    ServiceNow query format: field=value^field2=value2^ORfield3LIKEvalue3
    Operators: =, !=, LIKE, STARTSWITH, ENDSWITH, >, <, >=, <=, IN, ISEMPTY, ISNOTEMPTY

    Args:
        records: Records to filter.
        query_string: ServiceNow encoded query string.

    Returns:
        Filtered records.
    """
    # Split on ^ (AND) — simplified, doesn't handle ^OR properly but works for prototype
    conditions = query_string.split("^")

    for condition in conditions:
        condition = condition.strip()
        if not condition or condition.startswith("OR"):
            continue

        # Parse operator and operands
        parsed = _parse_condition(condition)
        if parsed:
            field, operator, value = parsed
            records = [r for r in records if _matches_condition(r, field, operator, value)]

    return records


def _parse_condition(condition: str) -> tuple[str, str, str] | None:
    """Parse a single ServiceNow query condition.

    Returns (field, operator, value) or None if unparseable.
    """
    # Try operators in order of specificity (longer first)
    operators = [
        ("STARTSWITH", "STARTSWITH"),
        ("ENDSWITH", "ENDSWITH"),
        ("ISNOTEMPTY", "ISNOTEMPTY"),
        ("ISEMPTY", "ISEMPTY"),
        ("LIKE", "LIKE"),
        ("NOT LIKE", "NOT LIKE"),
        ("IN", "IN"),
        ("!=", "!="),
        (">=", ">="),
        ("<=", "<="),
        (">", ">"),
        ("<", "<"),
        ("=", "="),
    ]

    for op_str, op_name in operators:
        if op_str in condition:
            parts = condition.split(op_str, 1)
            if len(parts) == 2:
                return parts[0].strip(), op_name, parts[1].strip()
            elif op_name in ("ISEMPTY", "ISNOTEMPTY"):
                return parts[0].strip(), op_name, ""

    return None


def _matches_condition(
    record: dict[str, Any], field: str, operator: str, value: str
) -> bool:
    """Check if a record matches a condition."""
    record_value = record.get(field)

    if operator == "ISEMPTY":
        return record_value is None or record_value == ""
    if operator == "ISNOTEMPTY":
        return record_value is not None and record_value != ""

    if record_value is None:
        return operator == "!="

    record_str = str(record_value).lower()
    value_str = value.lower()

    match operator:
        case "=":
            return record_str == value_str
        case "!=":
            return record_str != value_str
        case "LIKE":
            return value_str in record_str
        case "NOT LIKE":
            return value_str not in record_str
        case "STARTSWITH":
            return record_str.startswith(value_str)
        case "ENDSWITH":
            return record_str.endswith(value_str)
        case "IN":
            allowed = [v.strip().lower() for v in value.split(",")]
            return record_str in allowed
        case ">":
            return _compare(record_value, value) > 0
        case "<":
            return _compare(record_value, value) < 0
        case ">=":
            return _compare(record_value, value) >= 0
        case "<=":
            return _compare(record_value, value) <= 0
        case _:
            return record_str == value_str


def _compare(a: Any, b: str) -> int:
    """Compare two values numerically if possible, otherwise as strings."""
    try:
        return (float(a) > float(b)) - (float(a) < float(b))
    except (ValueError, TypeError):
        a_str = str(a).lower()
        b_str = b.lower()
        return (a_str > b_str) - (a_str < b_str)


if __name__ == "__main__":
    logger.info("Starting Mock ServiceNow API on http://localhost:8001")
    logger.info("Table API: GET http://localhost:8001/api/now/table/{table_name}")
    logger.info("Health: GET http://localhost:8001/health")
    uvicorn.run(app, host="0.0.0.0", port=8001)
