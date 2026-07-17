"""Circuit breaker — stops agent after N consecutive tool failures.

Prevents cascading failures when ServiceNow or tools are degraded.
After threshold failures, the circuit "opens" and subsequent requests
fail fast with a clear message instead of waiting for timeouts.

In production, this would use a shared state store.
For the hackathon, uses in-memory state (resets on restart).
"""

import time
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Configuration
FAILURE_THRESHOLD = 3  # Open circuit after 3 consecutive failures
RECOVERY_TIMEOUT = 60  # Seconds before trying again (half-open state)

# States
STATE_CLOSED = "closed"  # Normal — requests pass through
STATE_OPEN = "open"  # Tripped — requests fail fast
STATE_HALF_OPEN = "half_open"  # Testing — allow one request through


class CircuitBreaker:
    """Circuit breaker for tool invocations."""

    def __init__(self, name: str = "default"):
        self.name = name
        self.state = STATE_CLOSED
        self.failure_count = 0
        self.last_failure_time: float = 0
        self.success_count = 0

    def can_proceed(self) -> dict[str, Any] | None:
        """Check if a request can proceed.

        Returns:
            None if request can proceed.
            Error dict if circuit is open.
        """
        if self.state == STATE_CLOSED:
            return None

        if self.state == STATE_OPEN:
            # Check if recovery timeout has elapsed
            elapsed = time.time() - self.last_failure_time
            if elapsed >= RECOVERY_TIMEOUT:
                self.state = STATE_HALF_OPEN
                logger.info(f"Circuit breaker [{self.name}]: half-open, testing...")
                return None
            else:
                remaining = int(RECOVERY_TIMEOUT - elapsed)
                return {
                    "error": "circuit_open",
                    "message": f"Service temporarily unavailable due to repeated failures. Retrying in {remaining} seconds.",
                }

        # STATE_HALF_OPEN — allow one request
        return None

    def record_success(self) -> None:
        """Record a successful request."""
        if self.state == STATE_HALF_OPEN:
            logger.info(f"Circuit breaker [{self.name}]: closed (recovered)")
        self.state = STATE_CLOSED
        self.failure_count = 0
        self.success_count += 1

    def record_failure(self) -> None:
        """Record a failed request."""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.failure_count >= FAILURE_THRESHOLD:
            self.state = STATE_OPEN
            logger.warning(
                f"Circuit breaker [{self.name}]: OPEN after {self.failure_count} consecutive failures"
            )

    def get_status(self) -> dict[str, Any]:
        """Get current circuit breaker status."""
        return {
            "state": self.state,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "threshold": FAILURE_THRESHOLD,
            "recovery_timeout_seconds": RECOVERY_TIMEOUT,
        }

    def reset(self) -> None:
        """Reset circuit breaker (for testing)."""
        self.state = STATE_CLOSED
        self.failure_count = 0
        self.success_count = 0


# Global circuit breaker instance for the agent
agent_circuit_breaker = CircuitBreaker(name="chat-agent")
