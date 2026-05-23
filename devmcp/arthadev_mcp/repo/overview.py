"""Repo overview + feature flags."""

import json
import re

from . import _fs


def repo_overview() -> dict:
    root = _fs.repo_root()
    pkg_path = root / "package.json"
    if not pkg_path.exists():
        return {"error": True, "message": f"No package.json at {root}."}
    try:
        pkg = json.loads(_fs.read_text(pkg_path))
    except json.JSONDecodeError as e:
        return {"error": True, "message": f"package.json parse error: {e}"}

    deps = pkg.get("dependencies", {})
    framework = "unknown"
    if "react" in deps and "vite" in pkg.get("devDependencies", {}):
        framework = "react+vite"
    elif "next" in deps:
        framework = "nextjs"
    elif "react" in deps:
        framework = "react"

    # Likely tenant config — look for CLAUDE.md hints + module count.
    modules = []
    modules_dir = root / "src" / "modules"
    if modules_dir.exists():
        modules = sorted(
            d.name for d in modules_dir.iterdir() if d.is_dir() and not d.name.startswith(".")
        )

    return {
        "repo_path": str(root),
        "name": pkg.get("name"),
        "version": pkg.get("version"),
        "framework": framework,
        "scripts": list((pkg.get("scripts") or {}).keys()),
        "dependency_count": len(deps),
        "key_libs": _key_libs(deps),
        "modules_count": len(modules),
        "modules": modules,
        "has_claude_md": (root / "CLAUDE.md").exists(),
    }


def _key_libs(deps: dict) -> list[str]:
    interesting = [
        "react", "react-dom", "react-router", "react-router-dom", "vite",
        "@reduxjs/toolkit", "react-redux", "antd", "tailwindcss",
        "@auth0/auth0-react", "i18next", "react-i18next", "axios", "apisauce",
        "wagmi", "viem", "ethers", "tronweb", "stripe", "@microsoft/signalr",
    ]
    return sorted({lib: deps[lib] for lib in interesting if lib in deps}.items())  # type: ignore[return-value]


def list_feature_flags() -> dict:
    """All `VITE_APP_*` and `VITE_*` flag names referenced via window.runtimeConfig or import.meta.env."""
    matches = _fs.grep(
        r"(window\.runtimeConfig|import\.meta\.env)\.VITE_[A-Z0-9_]+",
        max_matches=2000,
    )
    flag_pattern = re.compile(r"VITE_[A-Z0-9_]+")
    seen: dict[str, list[dict]] = {}
    for m in matches:
        for flag in flag_pattern.findall(m["text"]):
            seen.setdefault(flag, []).append({"file": m["file"], "line": m["line"]})
    flags = [
        {"name": name, "occurrences": len(refs), "sample_files": [r["file"] for r in refs[:3]]}
        for name, refs in sorted(seen.items())
    ]
    return {"count": len(flags), "flags": flags}
