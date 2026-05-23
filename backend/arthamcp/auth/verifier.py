"""Auth0 JWT verifier — implements the MCP SDK's TokenVerifier protocol.

Tokens are issued by Auth0 (the issuer in settings.auth0_domain) with audience
`settings.auth0_audience` (the Neo Bank API). We validate signature, audience,
issuer, expiry — anything else (per-tool scope checks, etc.) is left to tools.
"""

import logging
from typing import Any

import jwt
from jwt import PyJWKClient
from mcp.server.auth.provider import AccessToken, TokenVerifier

from ..config import settings

log = logging.getLogger("arthamcp.auth.verifier")


class Auth0TokenVerifier(TokenVerifier):
    def __init__(self) -> None:
        self._jwks_client = PyJWKClient(
            f"https://{settings.auth0_domain}/.well-known/jwks.json",
            cache_keys=True,
            lifespan=3600,
        )

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)
            claims: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=settings.auth0_audience,
                issuer=f"https://{settings.auth0_domain}/",
                options={"require": ["exp", "iat", "aud", "iss", "sub"]},
            )
        except Exception as e:
            log.warning("Auth0 JWT verification failed: %s", e)
            return None
        aud = claims.get("aud")
        return AccessToken(
            token=token,
            client_id=str(claims.get("azp") or claims.get("client_id") or "unknown"),
            scopes=(claims.get("scope") or "").split(),
            expires_at=int(claims.get("exp", 0)),
            resource=aud if isinstance(aud, str) else None,
        )
