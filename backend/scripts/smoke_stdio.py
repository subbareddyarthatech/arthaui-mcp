"""Smoke-test the arthamcp stdio server by speaking MCP to it directly."""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> int:
    backend = Path(__file__).resolve().parent.parent
    params = StdioServerParameters(
        command=str(backend / ".venv" / "Scripts" / "arthamcp.exe"),
        args=[],
        env=None,  # inherit
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("Tools advertised by arthamcp:")
            for t in tools.tools:
                print(f"  - {t.name}: {(t.description or '').splitlines()[0]}")
            return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
