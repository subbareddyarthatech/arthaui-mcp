"""Aggregate everything Claude needs to modify a screen — in ONE call.

The goal: replace the typical Read+Grep+Read+Grep cycle when starting a modification.
Returns the screen file + imports + hooks + redux usage + dispatched actions + API
calls made + child JSX components + routes that target this screen + PRs touching it.
"""

import re
from pathlib import Path

from . import _fs

IMPORT_RE = re.compile(r"^import\s+(?:(?P<def>[A-Za-z_$][\w$]*)\s*,?\s*)?(?:\{\s*(?P<named>[^}]+)\})?\s*from\s+['\"](?P<src>[^'\"]+)['\"]", re.MULTILINE)
USE_STATE_RE = re.compile(r"const\s+\[\s*([A-Za-z_$][\w$]*)\s*,\s*([A-Za-z_$][\w$]*)\s*\]\s*=\s*useState\(")
USE_SELECTOR_RE = re.compile(r"useSelector\(\s*\(\s*[A-Za-z_$]*[^)]*\)\s*=>\s*([^)]+?)\)")
USE_DISPATCH_RE = re.compile(r"useDispatch\(\s*\)")
USE_EFFECT_RE = re.compile(r"useEffect\(")
DISPATCH_CALL_RE = re.compile(r"dispatch\(\s*([A-Za-z_$][\w$]*)\(")
API_CALL_RE = re.compile(r"(?:[A-Za-z_$][\w$]*ApiClientMethods|appClientMethods)\.(?:get|post|put|delete)\(\s*[`\"']([^`\"']+)[`\"']")
JSX_COMPONENT_RE = re.compile(r"<\s*([A-Z][A-Za-z0-9_]+)\b")
PROPS_DESTRUCTURE_RE = re.compile(r"(?:function|const)\s+([A-Z][A-Za-z0-9_]*)\s*=?\s*[=(]\s*\(?\s*\{([^}]{0,500})\}")
ROUTE_LAZY_RE = re.compile(r"""const\s+([A-Za-z_$][\w$]*)\s*=\s*lazy\(\(\)\s*=>\s*import\(['\"]([^'\"]+)['\"]\)\)""")


def get_screen_brief(name_or_path: str, *, max_files: int = 25) -> dict:
    root = _fs.repo_root()
    target = _resolve_screen(root, name_or_path)
    if not target:
        return {"error": True, "message": f"Could not locate a screen file matching '{name_or_path}'."}

    text = _fs.read_text(target, max_bytes=512 * 1024)
    if not text:
        return {"error": True, "message": f"File {target} is empty or unreadable."}

    rel = _fs.rel(target)
    module = _module_of(rel)

    imports = []
    for m in IMPORT_RE.finditer(text):
        named = [n.strip() for n in (m.group("named") or "").split(",") if n.strip()]
        imports.append(
            {
                "default": m.group("def"),
                "named": named or None,
                "source": m.group("src"),
            }
        )

    use_state_vars = [
        {"state": s, "setter": setter}
        for s, setter in USE_STATE_RE.findall(text)
    ]
    use_selectors = [s.strip()[:200] for s in USE_SELECTOR_RE.findall(text)]
    uses_dispatch = bool(USE_DISPATCH_RE.search(text))
    use_effects_count = len(USE_EFFECT_RE.findall(text))
    dispatched_actions = sorted(set(DISPATCH_CALL_RE.findall(text)))
    api_calls = sorted(set(API_CALL_RE.findall(text)))

    # Props destructure from the first PascalCase function/const.
    props = None
    pm = PROPS_DESTRUCTURE_RE.search(text)
    if pm:
        props = {
            "component": pm.group(1),
            "destructured": [p.strip().split("=")[0].split(":")[0].strip()
                             for p in pm.group(2).split(",") if p.strip()],
        }

    # Child JSX components — capitalised tags actually referenced.
    children = []
    for m in JSX_COMPONENT_RE.finditer(text):
        n = m.group(1)
        if n not in ("React", "Fragment", "Suspense"):
            children.append(n)
    child_components = sorted(set(children))

    # Routes that target this component — search routesConfig files. Match by
    # resolving each lazy import path; this avoids false positives when many
    # files share a common name (e.g. every module has an "index.jsx").
    component_name = Path(rel).stem
    routes_pointing_here = _find_routes_for(root, component_name, target)

    # Service functions imported from httpServices.
    service_functions: list[str] = []
    for imp in imports:
        if imp["source"] and "httpService" in imp["source"]:
            service_functions.extend(imp["named"] or [])

    return {
        "screen": component_name,
        "file": rel,
        "module": module,
        "props": props,
        "imports_count": len(imports),
        "imports_sample": imports[:max_files],
        "hooks": {
            "useState_vars": use_state_vars,
            "useSelector_expressions": use_selectors,
            "uses_dispatch": uses_dispatch,
            "useEffect_count": use_effects_count,
        },
        "dispatched_actions": dispatched_actions,
        "api_calls": api_calls,
        "service_functions_imported": sorted(set(service_functions)),
        "child_components": child_components,
        "routes_pointing_here": routes_pointing_here,
        "next_steps_hint": (
            "Use Read on `file` to see source for a precise edit. The lists above tell you "
            "WHAT the screen touches — you don't need to grep them yourself."
        ),
    }


def _resolve_screen(root: Path, q: str) -> Path | None:
    """Resolve a screen by partial filename match (case-insensitive)."""
    q_norm = q.lower().replace("\\", "/")
    # Exact path inside the repo?
    candidate = root / q
    if candidate.exists() and candidate.is_file():
        return candidate
    src = root / "src"
    if not src.exists():
        return None
    matches: list[Path] = []
    for ext in ("*.jsx", "*.tsx"):
        for p in src.rglob(ext):
            if any(part in _fs.IGNORED_DIRS for part in p.parts):
                continue
            if q_norm in p.as_posix().lower() or q_norm == p.stem.lower():
                matches.append(p)
    if not matches:
        return None
    # Prefer top-level (shorter) paths.
    matches.sort(key=lambda p: (len(p.parts), p.as_posix().lower()))
    return matches[0]


def _module_of(rel: str) -> str | None:
    parts = Path(rel).as_posix().split("/")
    if "modules" in parts:
        idx = parts.index("modules")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    return None


def _find_routes_for(root: Path, component_name: str, screen_path: Path) -> list[dict]:
    """Look in routesConfig*.{js,jsx} files for entries that resolve to this screen file."""
    out: list[dict] = []
    candidates = [p for p in _fs.walk("src", ("*.js", "*.jsx")) if "routesConfig" in p.name]
    candidates.append(root / "src" / "core" / "layout" / "appRoutes.jsx")
    seen = set()
    screen_real = screen_path.resolve()
    for path in candidates:
        if not path.exists() or path in seen:
            continue
        seen.add(path)
        text = _fs.read_text(path)
        if not text:
            continue
        # Build identifier -> resolved file map by trying each lazy import path.
        lazy_to_file: dict[str, Path] = {}
        for m in ROUTE_LAZY_RE.finditer(text):
            ident, import_str = m.group(1), m.group(2)
            resolved = _resolve_import(path, import_str)
            if resolved and resolved.resolve() == screen_real:
                lazy_to_file[ident] = resolved
        if not lazy_to_file:
            continue
        # Now find `path:` lines that use any of these identifiers nearby.
        for ident in lazy_to_file:
            for m in re.finditer(rf"\b{re.escape(ident)}\b", text):
                # Walk back/forward up to ~5 lines to find a `path:` declaration.
                window_start = text.rfind("{", 0, m.start())
                window_end = text.find("}", m.end())
                if window_start == -1 or window_end == -1:
                    continue
                window = text[window_start:window_end]
                path_m = re.search(r"""path\s*:\s*["']([^"']+)["']""", window)
                if path_m:
                    ln = text[:m.start()].count("\n") + 1
                    rec = {
                        "route_path": path_m.group(1),
                        "component_identifier": ident,
                        "declared_in": _fs.rel(path),
                        "line": ln,
                    }
                    # Dedupe by (route_path, declared_in) — multiple matches of the
                    # same identifier within one file point at the same route.
                    if not any(
                        r["route_path"] == rec["route_path"]
                        and r["declared_in"] == rec["declared_in"]
                        for r in out
                    ):
                        out.append(rec)
    return out


def _resolve_import(declaring_file: Path, import_str: str) -> Path | None:
    """Resolve a relative import like '../foo/Bar' from the declaring file's perspective."""
    if not import_str.startswith("."):
        return None
    base = declaring_file.parent
    candidate = (base / import_str).resolve()
    # Try common extensions if not exact match.
    if candidate.exists() and candidate.is_file():
        return candidate
    for ext in (".jsx", ".tsx", ".js", ".ts"):
        if candidate.with_suffix(ext).exists():
            return candidate.with_suffix(ext)
    # Try as a directory with an index file.
    if candidate.is_dir():
        for ext in (".jsx", ".tsx", ".js", ".ts"):
            idx = candidate / f"index{ext}"
            if idx.exists():
                return idx
    return None
