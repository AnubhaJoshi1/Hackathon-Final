"""Tool: find_similar_solutions

Find existing applications that provide similar capabilities to a described need.
Uses keyword matching against application name, description, category, and used_for fields.
"""

import re
from typing import Any

from mcp_server.data.data_source import DataSource
from mcp_server.shared.response import success_response, not_found_response
from mcp_server.shared.validation import validate_input


TOOL_NAME = "find_similar_solutions"
TABLE = "cmdb_ci_appl"

# Common stop words to exclude from keyword matching
_STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "can", "shall", "to", "of", "in", "for",
    "on", "with", "at", "by", "from", "as", "into", "through", "during",
    "before", "after", "above", "below", "between", "and", "but", "or",
    "not", "no", "all", "each", "every", "both", "few", "more", "most",
    "other", "some", "such", "than", "too", "very", "just", "about",
    "that", "this", "these", "those", "it", "its", "we", "our", "i",
    "need", "want", "looking", "find", "something", "like", "similar",
}

# Fields to search against for similarity
_SEARCH_FIELDS = ["name", "short_description", "category", "subcategory", "used_for"]


def handle(params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Find applications similar to a described capability.

    Args:
        params: Validated input parameters (capability_description, limit).
        context: User context. Must contain 'data_source'.

    Returns:
        Ranked list of matching applications with relevance explanation.
    """
    # Validate input
    validation_error = validate_input(TOOL_NAME, params)
    if validation_error:
        return validation_error

    data_source: DataSource = context["data_source"]

    description = params["capability_description"]
    limit = params.get("limit", 5)

    # Tokenize the capability description into keywords
    keywords = _extract_keywords(description)

    if not keywords:
        return not_found_response(
            "Could not extract meaningful keywords from the description. "
            "Please provide more specific terms about the capability you need."
        )

    # Get all applications
    result = data_source.query(table=TABLE, limit=100)
    if "error" in result:
        return result

    apps = result.get("result", [])
    if not apps:
        return not_found_response("No applications found in the CMDB.")

    # Score each application
    scored_apps = []
    for app in apps:
        score, matched_keywords = _score_application(app, keywords)
        if score > 0:
            scored_apps.append({
                "application": {
                    "name": app.get("name", ""),
                    "category": app.get("category", ""),
                    "short_description": app.get("short_description", ""),
                    "operational_status": app.get("operational_status", ""),
                    "used_for": app.get("used_for", ""),
                    "business_criticality": app.get("business_criticality", ""),
                    "vendor": app.get("vendor", ""),
                },
                "relevance_score": score,
                "matched_keywords": matched_keywords,
                "match_explanation": _build_explanation(app, matched_keywords),
            })

    if not scored_apps:
        return not_found_response(
            f"No applications found matching the capability: '{description}'. "
            f"Keywords searched: {', '.join(keywords)}"
        )

    # Sort by score descending, take top N
    scored_apps.sort(key=lambda x: x["relevance_score"], reverse=True)
    top_results = scored_apps[:limit]

    return success_response(
        data=top_results,
        message=f"Found {len(top_results)} application(s) with similar capabilities.",
        metadata={"keywords_used": keywords, "total_matches": len(scored_apps)},
    )


def _extract_keywords(text: str) -> list[str]:
    """Extract meaningful keywords from a text description.

    Args:
        text: The capability description.

    Returns:
        List of lowercase keywords (stop words removed, deduplicated).
    """
    # Tokenize: split on non-alphanumeric, lowercase
    words = re.findall(r"[a-zA-Z]+", text.lower())

    # Remove stop words and short words
    keywords = [w for w in words if w not in _STOP_WORDS and len(w) >= 3]

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for kw in keywords:
        if kw not in seen:
            seen.add(kw)
            unique.append(kw)

    return unique


def _score_application(app: dict[str, Any], keywords: list[str]) -> tuple[int, list[str]]:
    """Score an application against keywords.

    Args:
        app: Application record.
        keywords: Keywords to match.

    Returns:
        Tuple of (score, list of matched keywords).
    """
    score = 0
    matched = []

    # Build searchable text from relevant fields
    for field in _SEARCH_FIELDS:
        field_value = str(app.get(field, "")).lower()
        for keyword in keywords:
            if keyword in field_value:
                # Weight: name matches score higher
                if field == "name":
                    score += 3
                elif field in ("category", "subcategory"):
                    score += 2
                else:
                    score += 1
                if keyword not in matched:
                    matched.append(keyword)

    return score, matched


def _build_explanation(app: dict[str, Any], matched_keywords: list[str]) -> str:
    """Build a human-readable explanation of why this app matched.

    Args:
        app: The application record.
        matched_keywords: Keywords that matched.

    Returns:
        Explanation string.
    """
    name = app.get("name", "Unknown")
    category = app.get("category", "")
    parts = [f"'{name}'"]

    if category:
        parts.append(f"in category '{category}'")

    parts.append(f"matches keywords: {', '.join(matched_keywords)}")

    return " ".join(parts)
