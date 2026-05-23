"""Exercise the new tools against the real User repo (read-only — apply=False for mutators)."""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def _print(name, args, text, *, max=1500):
    print(f"\n=== {name}({args}) ===")
    try:
        obj = json.loads(text)
        print(json.dumps(obj, indent=2)[:max])
    except Exception:
        print(text[:max])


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
                ("get_design_system", {}),
                ("get_screen_brief", {"name_or_path": "VaultsRightpannel"}),
                ("get_screen_brief", {"name_or_path": "src/modules/cards/index.jsx"}),
                # Mutators in dry-run only (no apply) against real repo:
                ("add_redux_state_field",
                 {"module": "cards", "slice_key": "demoFlag", "default_value": "false", "loading": False, "apply": False}),
                ("add_translation_keys",
                 {"keys": {"common.demoMcp": "Demo from arthadev"}, "locales": ["en"], "apply": False}),
            ]:
                name, args = call
                r = await session.call_tool(name, args)
                _print(name, args, r.content[0].text)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
