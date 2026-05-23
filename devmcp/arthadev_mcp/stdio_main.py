"""Stdio entry point for arthadev-mcp. Logging goes to stderr — never stdout."""

import logging
import sys

from .server import create_mcp


def main() -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )
    mcp = create_mcp()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
