"""Smoke-test the arthadev-mcp stdio server."""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> int:
    venv = Path(__file__).resolve().parent.parent.parent / "backend" / ".venv"
    params = StdioServerParameters(
        command=str(venv / "Scripts" / "arthadev-mcp.exe"),
        args=[],
        env=None,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("Tools advertised by arthadev-mcp:")
            for t in tools.tools:
                first = (t.description or "").splitlines()[0] if t.description else ""
                print(f"  - {t.name}: {first}")
            return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
