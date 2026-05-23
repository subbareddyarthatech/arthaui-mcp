"""Wrap a route's `element:` JSX with an extra guard component.

E.g. transforms:
    element: withSuspense(Dashboard)
into:
    element: withSuspense(<KycRequired><Dashboard /></KycRequired>)

For routes already using ProtectedRoute, the guard nests INSIDE ProtectedRoute.
"""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer


def wrap_route_with_guard(
    module: str,
    path: str,
    guard_component: str,
    *,
    import_from: str | None = None,
    apply: bool = False,
) -> dict:
    _writer.assert_safe_name(module, "module")
    _writer.assert_safe_name(guard_component, "guard component")
    module_camel = _writer.camel_case(module)

    repo_root = _fs.repo_root()
    module_dir = repo_root / "src" / "modules" / module_camel
    if not module_dir.exists():
        return {"error": True, "message": f"Module '{module_camel}' does not exist."}

    rc_path = None
    for c in ("routesConfig.jsx", "routesConfig.js"):
        if (module_dir / c).exists():
            rc_path = module_dir / c
            break
    if not rc_path:
        return {"error": True, "message": f"No routesConfig in {module_camel}."}

    text = _fs.read_text(rc_path)
    if not text:
        return {"error": True, "message": "Empty routesConfig."}

    # Find the route entry: line with path: "<path>"
    path_re = re.compile(rf"""path\s*:\s*["']{re.escape(path)}["']""")
    m = path_re.search(text)
    if not m:
        return {
            "error": True,
            "message": f"No route entry with path '{path}' in {rc_path.name}.",
            "hint": "Check the exact string (URL params count).",
        }

    # Find the `element:` line that belongs to this route (within ~6 lines).
    surrounding_end = text.find("},", m.end())
    if surrounding_end == -1:
        surrounding_end = len(text)
    region = text[m.start():surrounding_end + 2]
    element_match = re.search(r"element\s*:\s*(withSuspense\([^)]+\)|<[^>]+>)", region)
    if not element_match:
        return {"error": True, "message": f"No `element:` found in route entry for '{path}'."}

    original_el = element_match.group(1)
    if guard_component in original_el:
        return {"error": True, "message": f"Route '{path}' is already wrapped with <{guard_component}>."}

    # Build replacement. If it's withSuspense(X), wrap X inside the guard.
    ws_m = re.match(r"withSuspense\(([A-Za-z_$][\w$]*)\)", original_el)
    if ws_m:
        inner = ws_m.group(1)
        new_el = f"withSuspense(<{guard_component}><{inner} /></{guard_component}>)"
    else:
        # JSX element like `<Component />`. Wrap directly.
        new_el = f"<{guard_component}>{original_el}</{guard_component}>"

    region_new = region.replace(original_el, new_el, 1)
    new_text = text[:m.start()] + region_new + text[m.start() + len(region):]

    # Add an import for the guard if not present.
    if guard_component not in new_text.split("const ")[0]:
        src = import_from or f"../../core/{guard_component}"
        import_line = f'\nimport {guard_component} from "{src}";'
        imports = list(re.finditer(r"^import .+;\s*$", new_text, re.MULTILINE))
        if imports:
            ip = imports[-1].end()
            new_text = new_text[:ip] + import_line + new_text[ip:]

    arts = [_writer.artifact(_fs.rel(rc_path), new_text, "update")]
    out = {
        "module": module_camel,
        "path": path,
        "guard": guard_component,
        "artifacts": arts,
    }
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out
