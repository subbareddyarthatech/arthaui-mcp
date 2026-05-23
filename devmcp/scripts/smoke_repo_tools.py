"""Exercise the new repo introspection tools against D:/Workspace/Web/User."""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> int:
    venv = Path(__file__).resolve().parent.parent.parent / "backend" / ".venv"
    env = os.environ.copy()
    env["LOCAL_REPO_PATH"] = r"D:\Workspace\Web\User"
    params = StdioServerParameters(
        command=str(venv / "Scripts" / "arthadev-mcp.exe"),
        args=[],
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for call in [
                ("repo_overview", {}),
                ("list_modules", {}),
                ("list_routes", {}),
                ("list_feature_flags", {}),
                ("get_design_system", {}),
                ("get_module", {"name": "wallets"}),
                ("find_components", {"query": "Vault"}),
                ("find_api_calls", {"endpoint_substring": "wallets/crypto/deposit"}),
            ]:
                name, args = call
                print(f"\n=== {name}({args}) ===")
                result = await session.call_tool(name, args)
                text = "\n".join(
                    block.text for block in result.content if block.type == "text"
                )
                # Pretty-print JSON, else raw.
                try:
                    obj = json.loads(text)
                    print(json.dumps(obj, indent=2)[:1800])
                except Exception:
                    print(text[:1800])
            return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
