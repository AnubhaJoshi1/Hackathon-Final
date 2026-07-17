"""Simulated Cognito authentication for the Chat Agent.

Provides JWT generation and validation that mimics the Cognito flow:
- Login endpoint issues a JWT with user identity and group claims
- /chat endpoint validates the JWT before processing
- Group-based access control (only members of allowed groups can access)

In production, this is replaced by:
- Cognito User Pool + Hosted UI (login)
- API Gateway Cognito Authorizer (validation)
- Entra ID federation (group membership)

For the hackathon, this proves the auth flow works end-to-end.
"""

import json
import time
import hmac
import hashlib
import base64
from typing import Any

# Secret key for signing JWTs (in production, Cognito uses RSA keys)
_JWT_SECRET = "cmdb-insight-hackathon-secret-key-2026"

# Token expiry (1 hour, same as Cognito default)
_TOKEN_EXPIRY_SECONDS = 3600

# Allowed groups (simulates Entra ID security groups)
ALLOWED_GROUPS = ["cmdb-admins", "cmdb-architects", "SG-OCIO-Technologies-Chat"]

# Mock user database (simulates Cognito User Pool + Entra ID group membership)
MOCK_USERS = {
    "architect": {
        "sub": "user-001",
        "email": "architect@severntrent.com",
        "name": "Solution Architect",
        "cognito:groups": ["cmdb-architects", "SG-OCIO-Technologies-Chat"],
    },
    "analyst": {
        "sub": "user-002",
        "email": "analyst@severntrent.com",
        "name": "Cost Analyst",
        "cognito:groups": ["SG-OCIO-Technologies-Chat"],
    },
    "admin": {
        "sub": "user-003",
        "email": "admin@severntrent.com",
        "name": "CMDB Admin",
        "cognito:groups": ["cmdb-admins", "cmdb-architects", "SG-OCIO-Technologies-Chat"],
    },
    "viewer": {
        "sub": "user-004",
        "email": "viewer@severntrent.com",
        "name": "Read-Only Viewer",
        "cognito:groups": ["cmdb-viewers"],
    },
    "unauthorized": {
        "sub": "user-005",
        "email": "external@company.com",
        "name": "External User",
        "cognito:groups": [],
    },
}


def authenticate(username: str, password: str | None = None) -> dict[str, Any]:
    """Authenticate a user and issue a JWT token.

    Simulates Cognito's InitiateAuth / TOKEN endpoint.

    Args:
        username: The username to authenticate.
        password: Password (ignored for hackathon — any password accepted for known users).

    Returns:
        Dict with id_token, access_token, expires_in, user info.
        Or error dict if user unknown or unauthorized.
    """
    # Look up user
    user = MOCK_USERS.get(username.lower())
    if not user:
        return {"error": "auth_failed", "message": f"User '{username}' not found."}

    # Check group membership
    user_groups = user.get("cognito:groups", [])
    has_access = any(g in ALLOWED_GROUPS for g in user_groups)
    if not has_access:
        return {
            "error": "access_denied",
            "message": f"User '{username}' is not a member of any authorized group. "
                       f"Required: one of {ALLOWED_GROUPS}",
        }

    # Generate JWT
    token = _generate_jwt(user)

    return {
        "id_token": token,
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": _TOKEN_EXPIRY_SECONDS,
        "user": {
            "username": username,
            "email": user["email"],
            "name": user["name"],
            "groups": user_groups,
        },
    }


def validate_token(token: str) -> dict[str, Any] | None:
    """Validate a JWT token and return claims.

    Simulates API Gateway Cognito Authorizer.

    Args:
        token: The Bearer token to validate.

    Returns:
        Claims dict if valid, None if invalid/expired.
    """
    if not token:
        return None

    # Strip "Bearer " prefix if present
    if token.startswith("Bearer "):
        token = token[7:]

    try:
        # Decode JWT (header.payload.signature)
        parts = token.split(".")
        if len(parts) != 3:
            return None

        # Verify signature
        expected_sig = _sign(f"{parts[0]}.{parts[1]}")
        if parts[2] != expected_sig:
            return None

        # Decode payload
        payload_json = base64.urlsafe_b64decode(parts[1] + "==")
        claims = json.loads(payload_json)

        # Check expiry
        if claims.get("exp", 0) < time.time():
            return None

        return claims

    except Exception:
        return None


def refresh_token(token: str) -> dict[str, Any] | None:
    """Refresh an expired token if the user is still valid.

    Simulates Cognito token refresh. In production, the client
    sends a refresh_token to Cognito's TOKEN endpoint.

    Args:
        token: The expired Bearer token.

    Returns:
        New token response if refreshable, None if not.
    """
    if not token:
        return None

    if token.startswith("Bearer "):
        token = token[7:]

    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None

        # Decode payload (even if expired — we just need the user identity)
        payload_json = base64.urlsafe_b64decode(parts[1] + "==")
        claims = json.loads(payload_json)

        # Verify signature is still valid (not tampered)
        expected_sig = _sign(f"{parts[0]}.{parts[1]}")
        if parts[2] != expected_sig:
            return None

        # Only refresh if expired within the last hour (grace period)
        exp = claims.get("exp", 0)
        now = time.time()
        if now - exp > 3600:  # Expired more than 1 hour ago — force re-login
            return None

        # Find the user and re-issue
        sub = claims.get("sub", "")
        for username, user in MOCK_USERS.items():
            if user["sub"] == sub:
                return authenticate(username)

        return None

    except Exception:
        return None


def _generate_jwt(user: dict[str, Any]) -> str:
    """Generate a JWT token for a user.

    Args:
        user: User dict with sub, email, name, cognito:groups.

    Returns:
        Signed JWT string.
    """
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user["sub"],
        "email": user["email"],
        "name": user["name"],
        "cognito:groups": ",".join(user.get("cognito:groups", [])),
        "iat": int(time.time()),
        "exp": int(time.time()) + _TOKEN_EXPIRY_SECONDS,
        "iss": "https://cognito-idp.eu-west-2.amazonaws.com/mock-user-pool",
    }

    header_b64 = base64.urlsafe_b64encode(json.dumps(header).encode()).rstrip(b"=").decode()
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    signature = _sign(f"{header_b64}.{payload_b64}")

    return f"{header_b64}.{payload_b64}.{signature}"


def _sign(data: str) -> str:
    """Sign data with HMAC-SHA256.

    Args:
        data: String to sign.

    Returns:
        Base64url-encoded signature.
    """
    sig = hmac.new(
        _JWT_SECRET.encode(),
        data.encode(),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(sig).rstrip(b"=").decode()
