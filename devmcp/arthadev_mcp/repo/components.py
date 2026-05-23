"""Component discovery — name-based search in src/core/shared/ and src/modules/*/components/."""

import re

from . import _fs


def find_components(query: str, limit: int = 30) -> dict:
    """Find UI components whose filename matches `query` (case-insensitive substring)."""
    q = (query or "").strip().lower()
    if not q:
        return {"error": True, "message": "query is required."}
    files = []
    files.extend(_fs.walk("src/core/shared", ("*.jsx", "*.tsx")))
    files.extend(_fs.walk("src/core/skeleton", ("*.jsx", "*.tsx")))
    files.extend(_fs.walk("src/modules", ("*.jsx", "*.tsx")))

    matches: list[dict] = []
    for p in files:
        if q not in p.stem.lower():
            continue
        signature = _component_signature(p)
        matches.append(
            {
                "file": _fs.rel(p),
                "name": p.stem,
                "category": _categorise(p),
                "signature": signature,
            }
        )
        if len(matches) >= limit:
            break
    return {"count": len(matches), "components": matches}


def _categorise(path) -> str:
    parts = path.parts
    if "core/shared" in path.as_posix():
        return "shared-primitive"
    if "core/skeleton" in path.as_posix():
        return "skeleton/loader"
    if "/components/" in path.as_posix():
        return "module-component"
    if "modules" in parts:
        return "module-top-level"
    return "other"


PROP_RE = re.compile(
    r"""(?:export\s+default\s+)?(?:function|const)\s+([A-Z][A-Za-z0-9_]*)\s*[=(].*?(?:\{([^}]{0,300})\}|\(([^)]{0,300})\))""",
    re.DOTALL,
)


def _component_signature(path) -> dict | None:
    text = _fs.read_text(path, max_bytes=8 * 1024)
    if not text:
        return None
    m = PROP_RE.search(text)
    if not m:
        return None
    return {"name": m.group(1), "props_hint": (m.group(2) or m.group(3) or "").strip()[:200]}
