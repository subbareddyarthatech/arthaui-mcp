"""Auth0 JWT verifier for the hosted (HTTP) variant of arthadev-mcp.

Mirrors arthamcp's pattern: validates signature against Auth0 JWKS, audience, issuer,
and expiry. Does not forward the token anywhere — arthadev-mcp is a self-contained
resource server.

Note: this audience is currently shared with arthamcp's Neo Bank API. Any user who
can call the Neo Bank API can ALSO use the dev tools. If you need stricter gating
(group / role / email check), add it in `verify_token` below before returning.
"""

import logging
from typing import Any

import jwt
from jwt import PyJWKClient
from mcp.server.auth.provider import AccessToken, TokenVerifier

from ..config import settings

log = logging.getLogger("arthadev.auth.verifier")


class Auth0TokenVerifier(TokenVerifier):
    def __init__(self) -> None:
        if not settings.auth0_domain:
            raise RuntimeError("AUTH0_DOMAIN must be set in hosted mode.")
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
            log.warning("JWT verification failed: %s", e)
            return None
        aud = claims.get("aud")
        return AccessToken(
            token=token,
            client_id=str(claims.get("azp") or claims.get("client_id") or "unknown"),
            scopes=(claims.get("scope") or "").split(),
            expires_at=int(claims.get("exp", 0)),
            resource=aud if isinstance(aud, str) else None,
        )
