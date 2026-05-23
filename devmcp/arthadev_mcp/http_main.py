"""HTTP streamable entry point for the hosted (Railway / Cloud Run) variant.

Differences vs stdio_main:
- Validates Auth0 JWTs per request via the MCP SDK's TokenVerifier protocol.
- Refuses filesystem writes (HOSTED_MODE=true) — tools return artifacts only.
- Publishes /.well-known/oauth-protected-resource so MCP clients can discover
  the Auth0 authorization server.
"""

import logging
import os

from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

from .auth.verifier import Auth0TokenVerifier
from .config import settings
from .server import create_mcp


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )

    if not settings.hosted_mode:
        raise RuntimeError(
            "HOSTED_MODE must be true for arthadev-mcp-http. Set the env var or use the stdio entry point."
        )
    if not (settings.auth0_domain and settings.auth0_audience):
        raise RuntimeError("AUTH0_DOMAIN and AUTH0_AUDIENCE must be set in hosted mode.")

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", str(settings.http_port)))
    public_url = settings.public_url or f"http://{host}:{port}"

    auth_settings = AuthSettings(
        issuer_url=AnyHttpUrl(f"https://{settings.auth0_domain}/"),
        resource_server_url=AnyHttpUrl(public_url),
        required_scopes=None,
    )

    mcp = create_mcp(
        token_verifier=Auth0TokenVerifier(),
        auth_settings=auth_settings,
        host=host,
        port=port,
    )
    logging.getLogger("arthadev").info(
        "Hosted arthadev-mcp on %s:%d (public=%s, repo=%s, issuer=https://%s/)",
        host, port, public_url, settings.local_repo_path, settings.auth0_domain,
    )
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
