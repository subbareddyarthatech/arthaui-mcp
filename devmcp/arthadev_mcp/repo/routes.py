"""Route extraction — scans every routesConfig*.{js,jsx} for `path:` declarations."""

import re

from . import _fs

PATH_RE = re.compile(r"""path\s*:\s*["']([^"']+)["']""")
INDEX_RE = re.compile(r"""index\s*:\s*true""")
LAZY_RE = re.compile(r"""lazy\(\s*\(\s*\)\s*=>\s*import\(["']([^"']+)["']\)\s*\)""")
ELEMENT_NAME_RE = re.compile(r"""element\s*:\s*(?:withSuspense\()?<?([A-Z][A-Za-z0-9_]+)""")


def list_routes() -> dict:
    files = [p for p in _fs.walk("src", ("*.js", "*.jsx")) if "routesConfig" in p.name]
    files += [p for p in _fs.walk("src/core/layout", ("*.js", "*.jsx")) if "Routes" in p.name]
    files = sorted(set(files))
    if not files:
        return {"count": 0, "routes": [], "files_scanned": 0}

    routes: list[dict] = []
    seen_paths: set[str] = set()
    for path in files:
        rel = _fs.rel(path)
        text = _fs.read_text(path)
        # Build a mapping from local identifier -> import path within this file.
        lazy_imports: dict[str, str] = {}
        for ident_line in text.splitlines():
            for m in LAZY_RE.finditer(ident_line):
                # Capture nearby `const NAME = lazy(...)` on same line.
                ident_match = re.search(r"""const\s+([A-Z][A-Za-z0-9_]+)\s*=""", ident_line)
                if ident_match:
                    lazy_imports[ident_match.group(1)] = m.group(1)
        for ln, line in enumerate(text.splitlines(), 1):
            for pm in PATH_RE.finditer(line):
                path_val = pm.group(1)
                elem_match = ELEMENT_NAME_RE.search(line)
                # Element may be on the next 1-2 lines.
                if not elem_match:
                    look = "\n".join(text.splitlines()[ln : ln + 3])
                    elem_match = ELEMENT_NAME_RE.search(look)
                elem_name = elem_match.group(1) if elem_match else None
                key = f"{rel}|{ln}|{path_val}"
                if key in seen_paths:
                    continue
                seen_paths.add(key)
                routes.append(
                    {
                        "path": path_val,
                        "component_identifier": elem_name,
                        "component_source": lazy_imports.get(elem_name) if elem_name else None,
                        "declared_in": rel,
                        "line": ln,
                    }
                )
        # Index routes (path: undefined, index: true).
        for ln, line in enumerate(text.splitlines(), 1):
            if INDEX_RE.search(line):
                elem_match = ELEMENT_NAME_RE.search(line)
                if not elem_match:
                    look = "\n".join(text.splitlines()[ln : ln + 3])
                    elem_match = ELEMENT_NAME_RE.search(look)
                elem_name = elem_match.group(1) if elem_match else None
                routes.append(
                    {
                        "path": "(index)",
                        "component_identifier": elem_name,
                        "component_source": lazy_imports.get(elem_name) if elem_name else None,
                        "declared_in": rel,
                        "line": ln,
                    }
                )
    return {"count": len(routes), "files_scanned": len(files), "routes": routes}
