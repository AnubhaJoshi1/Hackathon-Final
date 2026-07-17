"""Table deny-list management.

Loads and checks the configurable deny-list of CMDB tables
that cannot be queried regardless of user permissions.
"""

import json
import os
from pathlib import Path
from typing import List

# Default path to deny-list config file
_DEFAULT_DENY_LIST_PATH = Path(__file__).parent.parent / "config" / "deny_list.json"

# Module-level cache
_deny_list: List[str] | None = None


def _load_deny_list() -> List[str]:
    """Load deny-list from environment variable or config file.

    Priority:
        1. TABLE_DENY_LIST environment variable (JSON array string)
        2. config/deny_list.json file
    """
    env_value = os.environ.get("TABLE_DENY_LIST")
    if env_value:
        try:
            tables = json.loads(env_value)
            if isinstance(tables, list):
                return [t.lower().strip() for t in tables]
        except json.JSONDecodeError:
            pass

    # Fall back to config file
    if _DEFAULT_DENY_LIST_PATH.exists():
        with open(_DEFAULT_DENY_LIST_PATH, "r") as f:
            tables = json.load(f)
            return [t.lower().strip() for t in tables]

    return []


def get_deny_list() -> List[str]:
    """Get the current table deny-list.

    Returns:
        List of table names that are denied.
    """
    global _deny_list
    if _deny_list is None:
        _deny_list = _load_deny_list()
    return _deny_list


def is_table_denied(table: str) -> bool:
    """Check if a table is on the deny-list.

    Args:
        table: The ServiceNow table name to check.

    Returns:
        True if the table is denied, False otherwise.
    """
    return table.lower().strip() in get_deny_list()


def reload_deny_list() -> None:
    """Force reload of the deny-list (useful for testing)."""
    global _deny_list
    _deny_list = None
