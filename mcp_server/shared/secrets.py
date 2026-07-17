"""Mock AWS Secrets Manager client.

In production, this calls AWS Secrets Manager to retrieve ServiceNow
service account credentials. For the hackathon, it reads from environment
variables but uses the same interface pattern.

Production usage:
    creds = get_secret("servicenow-service-account")
    client_id = creds["client_id"]
    client_secret = creds["client_secret"]
"""

import json
import os
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Mock secrets store (simulates Secrets Manager)
_MOCK_SECRETS: dict[str, dict[str, str]] = {
    "servicenow-service-account": {
        "client_id": os.environ.get("SERVICENOW_CLIENT_ID", "mock-client-id-001"),
        "client_secret": os.environ.get("SERVICENOW_CLIENT_SECRET", "mock-client-secret-xxxxx"),
        "instance_url": os.environ.get("SERVICENOW_INSTANCE", "http://localhost:8001"),
        "grant_type": "client_credentials",
    },
    "bedrock-config": {
        "model_id": os.environ.get("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-20250514-v1:0"),
        "region": os.environ.get("AWS_REGION", "us-east-1"),
    },
}


def get_secret(secret_name: str) -> dict[str, Any]:
    """Retrieve a secret by name.

    In production, this calls:
        boto3.client('secretsmanager').get_secret_value(SecretId=secret_name)

    For hackathon, reads from mock store / environment variables.

    Args:
        secret_name: The name/ARN of the secret in Secrets Manager.

    Returns:
        Dict of key-value pairs from the secret.

    Raises:
        KeyError: If secret not found.
    """
    # Try environment variable first (override for testing)
    env_key = f"SECRET_{secret_name.upper().replace('-', '_')}"
    env_value = os.environ.get(env_key)
    if env_value:
        try:
            return json.loads(env_value)
        except json.JSONDecodeError:
            return {"value": env_value}

    # Check mock store
    if secret_name in _MOCK_SECRETS:
        logger.info(f"Retrieved secret '{secret_name}' from mock store")
        return _MOCK_SECRETS[secret_name]

    raise KeyError(f"Secret '{secret_name}' not found. Available: {list(_MOCK_SECRETS.keys())}")


def get_servicenow_credentials() -> dict[str, str]:
    """Convenience method to get ServiceNow OAuth credentials.

    Returns:
        Dict with client_id, client_secret, instance_url, grant_type.
    """
    return get_secret("servicenow-service-account")


# Production implementation (commented out — swap in when deploying to AWS)
#
# import boto3
#
# def get_secret(secret_name: str) -> dict[str, Any]:
#     client = boto3.client("secretsmanager", region_name="eu-west-2")
#     response = client.get_secret_value(SecretId=secret_name)
#     return json.loads(response["SecretString"])
