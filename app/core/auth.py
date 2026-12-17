"""
app/core/auth.py
────────────────
Optional API key authentication for standalone API consumers.

Supports both standard credentials:
  - Header: ``X-API-Key: <key>``
  - Header: ``Authorization: Bearer <key>``

Behavior:
  - When ``API_KEYS`` (or ``API_KEY``) is configured in environment / ``.env``,
    all protected endpoints require a matching key using constant-time comparison.
  - When no keys are configured, authentication is disabled so local/internal
    development continues to work without extra headers.
"""

import os
import secrets
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.core import config

_api_key_header = APIKeyHeader(
    name="X-API-Key",
    scheme_name="ApiKeyAuth",
    auto_error=False,
)
_bearer_scheme = HTTPBearer(
    scheme_name="BearerAuth",
    auto_error=False,
)


def get_configured_api_keys() -> list[str]:
    """
    Return the active list of accepted API keys.

    Checks environment variables dynamically if set at runtime, falling back
    to the values loaded in ``app.core.config``.
    """
    if "API_KEYS" in os.environ:
        return [k.strip() for k in os.environ["API_KEYS"].split(",") if k.strip()]
    if "API_KEY" in os.environ:
        return [k.strip() for k in os.environ["API_KEY"].split(",") if k.strip()]
    return list(config.API_KEYS)


def is_auth_enabled() -> bool:
    """Return True if at least one API key is configured."""
    return len(get_configured_api_keys()) > 0


async def verify_api_key(
    header_key: str | None = Security(_api_key_header),
    bearer: HTTPAuthorizationCredentials | None = Security(_bearer_scheme),
) -> str | None:
    """
    FastAPI dependency that enforces API key auth when ``API_KEYS`` is set.
    """
    allowed_keys = get_configured_api_keys()
    if not allowed_keys:
        return None

    candidate = header_key or (bearer.credentials if bearer else None)
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Provide 'X-API-Key' header or 'Authorization: Bearer <key>'.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    for valid_key in allowed_keys:
        if secrets.compare_digest(candidate, valid_key):
            return candidate

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid API key.",
        headers={"WWW-Authenticate": "Bearer"},
    )
