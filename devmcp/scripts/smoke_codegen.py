"""Drive the codegen tools end-to-end:

1. Dry-run scaffold_module against a temp dir → inspect artifacts
2. apply=True against the temp dir → verify files appear
3. scaffold_route, scaffold_api_service, scaffold_redux_action, scaffold_component
   against the now-real scaffolded module in the temp dir → verify patches
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def _print(name, args, result_text):
    print(f"\n=== {name}({args}) ===")
    try:
        obj = json.loads(result_text)
        print(json.dumps(obj, indent=2)[:1500])
    except Exception:
        print(result_text[:1500])


async def main() -> int:
    tmp_dir = Path(tempfile.mkdtemp(prefix="arthadev-smoke-"))
    (tmp_dir / "src" / "modules").mkdir(parents=True)
    (tmp_dir / "package.json").write_text('{"name":"smoke","version":"0.0.0"}', encoding="utf-8")
    print(f"Sandbox: {tmp_dir}")

    venv = Path(__file__).resolve().parent.parent.parent / "backend" / ".venv"
    env = os.environ.copy()
    env["LOCAL_REPO_PATH"] = str(tmp_dir)
    params = StdioServerParameters(
        command=str(venv / "Scripts" / "arthadev-mcp.exe"),
        args=[],
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 1. Dry-run module scaffold.
            r = await session.call_tool(
                "scaffold_module", {"name": "demoModule", "apply": False}
            )
            _print("scaffold_module(dry)", {"name": "demoModule"}, r.content[0].text)

            # 2. Apply.
            r = await session.call_tool(
                "scaffold_module", {"name": "demoModule", "apply": True}
            )
            _print("scaffold_module(apply)", {"name": "demoModule"}, r.content[0].text)

            # 3. Add a route.
            r = await session.call_tool(
                "scaffold_route",
                {"module": "demoModule", "path": "list", "component_name": "DemoList", "apply": True},
            )
            _print("scaffold_route(apply)", {"path": "list"}, r.content[0].text)

            # 4. Add an API call.
            r = await session.call_tool(
                "scaffold_api_service",
                {"module": "demoModule", "function_name": "fetchDemos",
                 "method": "get", "url": "demos", "apply": True},
            )
            _print("scaffold_api_service(apply)", {"fn": "fetchDemos"}, r.content[0].text)

            # 5. Add a redux action.
            r = await session.call_tool(
                "scaffold_redux_action",
                {"module": "demoModule", "action_name": "setItems",
                 "slice_key": "items", "apply": True},
            )
            _print("scaffold_redux_action(apply)", {"action": "setItems"}, r.content[0].text)

            # 6. Add a card component.
            r = await session.call_tool(
                "scaffold_component",
                {"module": "demoModule", "name": "DemoCard",
                 "kind": "card", "props": ["title", "value"], "apply": True},
            )
            _print("scaffold_component(apply)", {"name": "DemoCard"}, r.content[0].text)

    print("\n========= Final file tree =========")
    for p in sorted(tmp_dir.rglob("*")):
        if p.is_file():
            rel = p.relative_to(tmp_dir).as_posix()
            print(f"  {rel}")

    print("\n========= routesConfig.jsx =========")
    print((tmp_dir / "src/modules/demoModule/routesConfig.jsx").read_text(encoding="utf-8"))

    print("\n========= demoModule.reducer.js =========")
    print((tmp_dir / "src/modules/demoModule/demoModule.reducer.js").read_text(encoding="utf-8"))

    print("\n========= httpServices.js =========")
    print((tmp_dir / "src/modules/demoModule/httpServices.js").read_text(encoding="utf-8"))

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
