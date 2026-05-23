"""Stdio entry point — local dev only.

In stdio mode there is no incoming HTTP request, so token validation by the MCP SDK
is skipped. Set ARTHA_ACCESS_TOKEN to a pre-acquired Auth0 access token for the Neo
Bank API (audience https://arthamoneydev.net). Tools will use it directly.

For production / multi-user, use the HTTP transport (`arthamcp-http`) which speaks
full OAuth 2.1.
"""

import logging
import os
import sys

from .server import create_mcp


def main() -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )
    if not os.environ.get("ARTHA_ACCESS_TOKEN"):
        print(
            "WARNING: ARTHA_ACCESS_TOKEN is not set. Tools will fail with NotLoggedIn. "
            "For local dev: paste a valid Auth0 access token (audience = Neo Bank API) "
            "into ARTHA_ACCESS_TOKEN.",
            file=sys.stderr,
            flush=True,
        )
    mcp = create_mcp()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
