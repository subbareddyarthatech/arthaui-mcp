"""Resolve the user's Auth0 access token for the current request.

In HTTP (OAuth) mode, the token comes from the MCP SDK's per-request contextvar
populated by AuthContextMiddleware after Auth0TokenVerifier accepted the JWT.

In stdio dev mode there is no request, so we accept a pre-acquired token from the
ARTHA_ACCESS_TOKEN env var (single-user local testing only).
"""

import os

import jwt
from mcp.server.auth.middleware.auth_context import get_access_token


class NotLoggedIn(RuntimeError):
    """No valid access token available in the current request."""


def _sub_from_jwt(access_token: str) -> str:
    try:
        claims = jwt.decode(access_token, options={"verify_signature": False})
        return str(claims.get("sub") or "")
    except jwt.PyJWTError:
        return ""


async def get_token_and_sub() -> tuple[str, str]:
    at = get_access_token()
    if at and at.token:
        return at.token, _sub_from_jwt(at.token)

    # Stdio dev fallback.
    env_token = os.environ.get("ARTHA_ACCESS_TOKEN")
    if env_token:
        return env_token, _sub_from_jwt(env_token)

    raise NotLoggedIn(
        "No authenticated user in this request. The MCP client must present a valid "
        "Auth0 access token (audience = the Neo Bank API)."
    )
