"""Copy real User UI files into a sandbox, run the three integration patchers, diff."""

import asyncio
import difflib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


REAL = Path(r"D:\Workspace\Web\User")
FILES_TO_COPY = [
    "src/core/layout/appRoutes.jsx",
    "src/core/layout/header.jsx",
    "src/store/index.js",
]


def _diff(before: str, after: str, path: str) -> str:
    return "\n".join(
        difflib.unified_diff(
            before.splitlines(),
            after.splitlines(),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
            lineterm="",
        )
    )


async def main() -> int:
    sandbox = Path(tempfile.mkdtemp(prefix="arthadev-patchers-"))
    # Make a fake module dir so the patcher passes its existence check.
    (sandbox / "src" / "modules" / "referralsTracking").mkdir(parents=True)
    (sandbox / "src" / "modules" / "referralsTracking" / "routesConfig.jsx").write_text(
        "export default [];", encoding="utf-8"
    )
    (sandbox / "src" / "modules" / "referralsTracking" / "referralsTracking.reducer.js").write_text(
        "export default (s={},a)=>s;", encoding="utf-8"
    )
    (sandbox / "package.json").write_text('{"name":"sandbox"}', encoding="utf-8")
    for rel in FILES_TO_COPY:
        src = REAL / rel
        dst = sandbox / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    print(f"Sandbox: {sandbox}")

    venv = Path(__file__).resolve().parent.parent.parent / "backend" / ".venv"
    env = os.environ.copy()
    env["LOCAL_REPO_PATH"] = str(sandbox)
    params = StdioServerParameters(
        command=str(venv / "Scripts" / "arthadev-mcp.exe"),
        args=[],
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            for tool, args in [
                ("register_module_in_app_routes",
                 {"module": "referralsTracking", "apply": True}),
                ("register_reducer_in_store",
                 {"module": "referralsTracking", "apply": True}),
                ("add_navigation_entry",
                 {"path": "/referrals-tracking", "label": "Referrals", "icon_class": "rewards-menu", "apply": True}),
            ]:
                r = await session.call_tool(tool, args)
                obj = json.loads(r.content[0].text)
                print(f"\n=== {tool}({args}) ===")
                if obj.get("error"):
                    print(json.dumps(obj, indent=2))
                    continue
                print("Applied:", obj.get("applied"))

    # Compute diffs vs the originals.
    for rel in FILES_TO_COPY:
        before = (REAL / rel).read_text(encoding="utf-8")
        after = (sandbox / rel).read_text(encoding="utf-8")
        d = _diff(before, after, rel)
        if d.strip():
            print(f"\n========= DIFF {rel} =========")
            print(d)
        else:
            print(f"\n(no changes to {rel})")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
