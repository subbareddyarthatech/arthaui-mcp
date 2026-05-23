"""Module listing + per-module breakdown."""

from pathlib import Path

from . import _fs


def list_modules() -> dict:
    root = _fs.repo_root()
    mods_dir = root / "src" / "modules"
    if not mods_dir.exists():
        return {"error": True, "message": f"No src/modules at {root}."}
    items = []
    for d in sorted(mods_dir.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        items.append(
            {
                "name": d.name,
                "has_routes": any((d / f"routesConfig{ext}").exists() for ext in (".js", ".jsx")),
                "has_http_service": any(
                    (d / n).exists() for n in ("httpService.js", "httpServices.js")
                ),
                "has_reducer": any(p.suffix == ".js" and "reducer" in p.name for p in d.iterdir()),
                "subdirs": sorted([s.name for s in d.iterdir() if s.is_dir()]),
            }
        )
    return {"count": len(items), "modules": items}


def get_module(name: str) -> dict:
    root = _fs.repo_root()
    mod = root / "src" / "modules" / name
    if not mod.exists():
        return {"error": True, "message": f"No module '{name}' under src/modules."}

    files = sorted(_fs.walk(f"src/modules/{name}"))
    rel_files = [_fs.rel(p) for p in files]

    # Categorise.
    routes = [f for f in rel_files if "routesConfig" in Path(f).name]
    services = [f for f in rel_files if Path(f).name.startswith("httpService")]
    reducers = [f for f in rel_files if "reducer" in Path(f).name and f.endswith(".js")]
    components = [
        f for f in rel_files
        if "/components/" in f and (f.endswith(".jsx") or f.endswith(".tsx"))
    ]
    top_level_views = [
        f for f in rel_files
        if Path(f).parent.name == name and (f.endswith(".jsx") or f.endswith(".tsx"))
    ]

    # API endpoints referenced from this module's services.
    api_calls: list[dict] = []
    for svc in services:
        text = _fs.read_text(root / svc)
        for ln, line in enumerate(text.splitlines(), 1):
            if "ClientMethods." in line and any(m in line for m in (".get(", ".post(", ".put(", ".delete(")):
                api_calls.append({"file": svc, "line": ln, "text": line.strip()[:200]})

    return {
        "name": name,
        "files_total": len(rel_files),
        "routes_files": routes,
        "service_files": services,
        "reducer_files": reducers,
        "top_level_views": top_level_views,
        "component_count": len(components),
        "component_files": components[:30],
        "api_calls_in_services": api_calls[:30],
        "subdirs": sorted([s.name for s in mod.iterdir() if s.is_dir()]),
    }
