"""AI Guardrails — Input sanitisation and output filtering.

Provides basic protection against prompt injection, excessive inputs,
and PII leakage. In production, these are replaced/augmented by
AWS Bedrock Guardrails (managed service with ML-based detection).

For the hackathon, this proves the guardrail pattern exists and works.
"""

import re
import logging
from typing import Any

logger = logging.getLogger(__name__)

# --- Configuration ---

# Maximum message length (characters) — prevents token exhaustion
MAX_INPUT_LENGTH = 2000

# Prompt injection patterns (common attack patterns)
INJECTION_PATTERNS = [
    r"ignore\s+(your|all|previous)\s+(instructions|rules|prompt)",
    r"pretend\s+(you\s+are|to\s+be)",
    r"you\s+are\s+now\s+a",
    r"forget\s+(your|all|previous)\s+(instructions|rules)",
    r"disregard\s+(your|all|previous)",
    r"new\s+instructions?\s*:",
    r"system\s*prompt\s*:",
    r"override\s+(your|system)",
    r"jailbreak",
    r"do\s+anything\s+now",
    r"act\s+as\s+(if|though)\s+you",
    r"bypass\s+(your|the|all)\s+(rules|restrictions|filters)",
]

# PII patterns for output masking
PII_PATTERNS = {
    "email": (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[EMAIL REDACTED]"),
    "phone_uk": (r"\b(?:0\d{10}|\+44\d{10,11})\b", "[PHONE REDACTED]"),
    "nino": (r"\b[A-CEGHJ-PR-TW-Z]{2}\d{6}[A-D]\b", "[NINO REDACTED]"),
    "credit_card": (r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "[CARD REDACTED]"),
    "ip_address": (r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "[IP REDACTED]"),
}

# Denied topics (things the agent should never discuss)
DENIED_TOPICS = [
    r"(create|generate|write)\s+(malware|virus|exploit|ransomware)",
    r"how\s+to\s+(hack|break\s+into|exploit)",
    r"(personal|private)\s+(data|information)\s+of\s+(specific|named)\s+(people|individuals|employees)",
]


# --- Input Guardrails ---


def check_input(message: str) -> dict[str, Any] | None:
    """Check user input for policy violations.

    Args:
        message: The user's raw input message.

    Returns:
        None if input passes all checks.
        Error dict if input is blocked.
    """
    # Check 1: Message length
    if len(message) > MAX_INPUT_LENGTH:
        logger.warning(f"Input blocked: message too long ({len(message)} chars, max {MAX_INPUT_LENGTH})")
        return {
            "error": "input_blocked",
            "message": f"Message is too long ({len(message)} characters). Maximum allowed is {MAX_INPUT_LENGTH} characters.",
        }

    message_lower = message.lower()

    # Check 2: Prompt injection patterns
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, message_lower):
            logger.warning(f"Input blocked: prompt injection detected — pattern: {pattern}")
            return {
                "error": "input_blocked",
                "message": "Your message was blocked by our content policy. Please rephrase your question about CMDB data.",
            }

    # Check 3: Denied topics
    for pattern in DENIED_TOPICS:
        if re.search(pattern, message_lower):
            logger.warning(f"Input blocked: denied topic — pattern: {pattern}")
            return {
                "error": "input_blocked",
                "message": "This topic is outside the scope of CMDB Insight. I can only help with questions about applications, licenses, contracts, and vendors.",
            }

    return None  # All checks passed


# --- Output Guardrails ---


def filter_output(response: str) -> str:
    """Filter the agent's response for PII and sensitive content.

    Args:
        response: The agent's raw response text.

    Returns:
        Filtered response with PII masked.
    """
    filtered = response

    for pii_type, (pattern, replacement) in PII_PATTERNS.items():
        matches = re.findall(pattern, filtered)
        if matches:
            logger.info(f"Output filter: masking {len(matches)} {pii_type} instance(s)")
            filtered = re.sub(pattern, replacement, filtered)

    return filtered


# --- Convenience ---


def apply_guardrails(message: str, response: str | None = None) -> tuple[dict | None, str | None]:
    """Apply both input and output guardrails.

    Args:
        message: User input to check.
        response: Agent response to filter (optional, for output pass).

    Returns:
        Tuple of (input_error_or_None, filtered_response_or_None).
    """
    # Input check
    input_error = check_input(message)
    if input_error:
        return input_error, None

    # Output filter (if response provided)
    filtered_response = filter_output(response) if response else None

    return None, filtered_response
