"""Structured audit logging for all tool invocations.

Logs every tool call with caller identity, tool name, parameters,
timestamp, and execution result. In production, this feeds CloudTrail.
For the hackathon, logs to a structured JSON file.
"""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Audit log file path (for hackathon — production uses CloudTrail)
_AUDIT_LOG_PATH = Path(__file__).parent.parent.parent / "audit_log.jsonl"


def log_invocation(
    tool_name: str,
    params: dict[str, Any],
    caller_identity: str | None = None,
    caller_groups: list[str] | None = None,
    result_status: str = "success",
    error_code: str | None = None,
    execution_time_ms: float | None = None,
) -> None:
    """Log a tool invocation to the audit trail.

    Args:
        tool_name: Name of the tool invoked.
        params: Input parameters (sanitized — no secrets).
        caller_identity: User ID or ARN of the caller.
        caller_groups: Cognito groups of the caller.
        result_status: 'success' or 'error'.
        error_code: Error code if failed.
        execution_time_ms: How long the invocation took.
    """
    audit_record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": "ToolInvocation",
        "tool_name": tool_name,
        "caller_identity": caller_identity or "anonymous",
        "caller_groups": caller_groups or [],
        "parameters": _sanitize_params(params),
        "result_status": result_status,
        "error_code": error_code,
        "execution_time_ms": execution_time_ms,
    }

    # Log to Python logger (appears in CloudWatch in production)
    logger.info(f"AUDIT: {json.dumps(audit_record)}")

    # Append to audit log file (simulates CloudTrail)
    try:
        with open(_AUDIT_LOG_PATH, "a") as f:
            f.write(json.dumps(audit_record) + "\n")
    except Exception as e:
        logger.warning(f"Failed to write audit log: {e}")


def _sanitize_params(params: dict[str, Any]) -> dict[str, Any]:
    """Remove sensitive values from params before logging.

    Args:
        params: Raw input parameters.

    Returns:
        Sanitized copy safe for logging.
    """
    sensitive_keys = {"token", "password", "secret", "api_key", "credential"}
    sanitized = {}
    for key, value in params.items():
        if any(s in key.lower() for s in sensitive_keys):
            sanitized[key] = "***REDACTED***"
        else:
            sanitized[key] = value
    return sanitized


class AuditContext:
    """Context manager for timing and logging tool invocations."""

    def __init__(self, tool_name: str, params: dict[str, Any], caller: str | None = None, groups: list[str] | None = None):
        self.tool_name = tool_name
        self.params = params
        self.caller = caller
        self.groups = groups
        self.start_time: float = 0

    def __enter__(self):
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed_ms = (time.time() - self.start_time) * 1000

        if exc_type:
            log_invocation(
                tool_name=self.tool_name,
                params=self.params,
                caller_identity=self.caller,
                caller_groups=self.groups,
                result_status="error",
                error_code=exc_type.__name__,
                execution_time_ms=round(elapsed_ms, 2),
            )
        else:
            log_invocation(
                tool_name=self.tool_name,
                params=self.params,
                caller_identity=self.caller,
                caller_groups=self.groups,
                result_status="success",
                execution_time_ms=round(elapsed_ms, 2),
            )

        return False  # Don't suppress exceptions
