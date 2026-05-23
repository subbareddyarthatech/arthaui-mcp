"""HTTP streamable entry point — MCP server as an OAuth 2.1 resource server.

Run mode: hosted (Railway / Cloud Run / VM). Each MCP client connection carries its
own user's Auth0-issued JWT in the `Authorization` header. Server validates the token
per request and forwards it to the Neo Bank microservices.

PORT defaults to 8000 locally; Railway / Cloud Run set the PORT env var.
PUBLIC_URL must match the URL the MCP server is reachable at — it's published in
`/.well-known/oauth-protected-resource` so clients can discover it.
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

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", str(settings.http_port)))
    public_url = settings.public_url or f"http://localhost:{port}"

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
    logging.getLogger("arthamcp").info(
        "Starting MCP HTTP server on %s:%d (public_url=%s, issuer=https://%s/)",
        host, port, public_url, settings.auth0_domain,
    )
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
