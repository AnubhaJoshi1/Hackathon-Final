"""Rate limiting per user per session.

Prevents denial-of-wallet attacks by limiting how many requests
a user can make within a time window.

In production, this would use Redis or DynamoDB for distributed state.
For the hackathon, uses in-memory tracking (resets on server restart).
"""

import time
import logging
from collections import defaultdict
from typing import Any

logger = logging.getLogger(__name__)

# Configuration
MAX_REQUESTS_PER_MINUTE = 10
MAX_REQUESTS_PER_HOUR = 60
WINDOW_MINUTE = 60  # seconds
WINDOW_HOUR = 3600  # seconds

# In-memory request tracking: {user_id: [timestamp, timestamp, ...]}
_request_history: dict[str, list[float]] = defaultdict(list)


def check_rate_limit(user_id: str) -> dict[str, Any] | None:
    """Check if a user has exceeded their rate limit.

    Args:
        user_id: The user identifier (email or sub from JWT).

    Returns:
        None if within limits.
        Error dict if rate limited.
    """
    now = time.time()
    history = _request_history[user_id]

    # Clean old entries (older than 1 hour)
    _request_history[user_id] = [t for t in history if now - t < WINDOW_HOUR]
    history = _request_history[user_id]

    # Check per-minute limit
    recent_minute = [t for t in history if now - t < WINDOW_MINUTE]
    if len(recent_minute) >= MAX_REQUESTS_PER_MINUTE:
        logger.warning(f"Rate limit (per-minute) hit for user: {user_id}")
        return {
            "error": "rate_limited",
            "message": f"Too many requests. Limit is {MAX_REQUESTS_PER_MINUTE} per minute. Please wait before trying again.",
        }

    # Check per-hour limit
    if len(history) >= MAX_REQUESTS_PER_HOUR:
        logger.warning(f"Rate limit (per-hour) hit for user: {user_id}")
        return {
            "error": "rate_limited",
            "message": f"Hourly request limit reached ({MAX_REQUESTS_PER_HOUR}/hour). Please try again later.",
        }

    # Record this request
    _request_history[user_id].append(now)
    return None


def get_usage(user_id: str) -> dict[str, Any]:
    """Get current usage stats for a user.

    Args:
        user_id: The user identifier.

    Returns:
        Dict with usage info.
    """
    now = time.time()
    history = _request_history.get(user_id, [])
    recent_minute = [t for t in history if now - t < WINDOW_MINUTE]
    recent_hour = [t for t in history if now - t < WINDOW_HOUR]

    return {
        "requests_this_minute": len(recent_minute),
        "requests_this_hour": len(recent_hour),
        "limit_per_minute": MAX_REQUESTS_PER_MINUTE,
        "limit_per_hour": MAX_REQUESTS_PER_HOUR,
    }


def reset_user(user_id: str) -> None:
    """Reset rate limit for a user (for testing)."""
    _request_history.pop(user_id, None)
