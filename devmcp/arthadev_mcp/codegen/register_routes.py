"""Patch src/core/layout/appRoutes.jsx to register a new module's routesConfig.

Three insertion points (all required — fails atomically if any anchor is missing):
  1. Destructured Promise.all assignment — add `<Module>Routes,`.
  2. Inside `Promise.all([...])` — add the dynamic `import(...).then(m=>m.default),` line.
  3. Inside `additionalModuleRoutes: [...]` — add `...<Module>Routes,`.

Each insertion preserves the surrounding indentation by sniffing existing siblings.
"""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer

APP_ROUTES_REL = "src/core/layout/appRoutes.jsx"


def register_module_in_app_routes(module: str, *, apply: bool = False) -> dict:
    _writer.assert_safe_name(module, "module name")
    module_camel = _writer.camel_case(module)
    module_pascal = _writer.pascal_case(module)
    routes_var = f"{module_pascal}Routes"

    repo_root = _fs.repo_root()
    target = repo_root / APP_ROUTES_REL
    if not target.exists():
        return _miss(f"{APP_ROUTES_REL} not found in repo.")
    text = _fs.read_text(target)
    if not text:
        return _miss(f"Could not read {APP_ROUTES_REL}.")

    module_dir = repo_root / "src" / "modules" / module_camel
    if not module_dir.exists():
        return _miss(f"Module dir not found at src/modules/{module_camel}. Scaffold it first.")
    rc_ext = None
    for ext in (".jsx", ".js"):
        if (module_dir / f"routesConfig{ext}").exists():
            rc_ext = ext
            break
    if not rc_ext:
        return _miss(f"No routesConfig.{{js,jsx}} found in src/modules/{module_camel}.")
    import_path = f"../../modules/{module_camel}/routesConfig{rc_ext}"

    if routes_var in text:
        return {
            "error": True,
            "message": f"{routes_var} already exists in {APP_ROUTES_REL} — module already registered.",
        }

    # ── 1. Destructured Promise.all assignment.
    # Anchor: `] = await Promise.all([`. The match starts at the `]` of the destructure.
    destructure_m = re.search(r"\]\s*=\s*await\s+Promise\.all\(\[", text)
    if not destructure_m:
        return _miss("Couldn't find `] = await Promise.all([` anchor.")
    destructure_close = destructure_m.start()  # position of `]`
    destructure_open = _matching_bracket_back(text, destructure_close, "[", "]")
    if destructure_open == -1:
        return _miss("Couldn't locate opening `[` of the destructure.")
    new_text = _insert_into_list(
        text, destructure_open, destructure_close,
        new_entry=routes_var, comma=",", default_indent="    ",
    )

    # ── 2. Promise.all([...]) imports list.
    # Recompute the anchor in `new_text` since indices shifted.
    all_m = re.search(r"=\s*await\s+Promise\.all\(\[", new_text)
    if not all_m:
        return _miss("Lost Promise.all anchor after step 1 (should not happen).")
    list_open = all_m.end() - 1  # position of `[`
    list_close = _matching_bracket(new_text, list_open, "[", "]")
    if list_close == -1:
        return _miss("Couldn't locate closing `]` of Promise.all imports.")
    new_text = _insert_into_list(
        new_text, list_open, list_close,
        new_entry=f'import("{import_path}").then((m) => m.default)',
        comma=",", default_indent="    ",
        match_sibling=r"^([ \t]+)import\(",
    )

    # ── 3. additionalModuleRoutes: [...].
    am_m = re.search(r"additionalModuleRoutes\s*:\s*\[", new_text)
    if not am_m:
        return _miss("Couldn't find `additionalModuleRoutes: [` anchor.")
    am_open = am_m.end() - 1
    am_close = _matching_bracket(new_text, am_open, "[", "]")
    if am_close == -1:
        return _miss("Couldn't locate closing `]` of additionalModuleRoutes array.")
    new_text = _insert_into_list(
        new_text, am_open, am_close,
        new_entry=f"...{routes_var}",
        comma=",", default_indent="  ",
        match_sibling=r"^([ \t]+)\.\.\.",
    )

    arts = [_writer.artifact(APP_ROUTES_REL, new_text, "update")]
    out = {
        "module": module_camel,
        "routes_var": routes_var,
        "import_path": import_path,
        "artifacts": arts,
    }
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out


def _insert_into_list(
    text: str,
    open_bracket_idx: int,
    close_bracket_idx: int,
    *,
    new_entry: str,
    comma: str = ",",
    default_indent: str = "  ",
    match_sibling: str = r"^([ \t]+)\S",
) -> str:
    """Insert `<indent><new_entry>,` on its own line just before close_bracket_idx,
    matching the indentation of existing siblings."""
    body = text[open_bracket_idx + 1:close_bracket_idx]
    indent_m = re.search(match_sibling, body, re.MULTILINE)
    indent = indent_m.group(1) if indent_m else default_indent

    # Replace the indent-portion of the line containing the closing bracket so
    # the new entry lands on its own correctly-indented line, and the closing
    # bracket keeps its original indent.
    line_start = text.rfind("\n", 0, close_bracket_idx) + 1
    indent_before_close = text[line_start:close_bracket_idx]
    new_block = f"{indent}{new_entry}{comma}\n{indent_before_close}"
    return text[:line_start] + new_block + text[close_bracket_idx:]


def _miss(msg: str) -> dict:
    return {
        "error": True,
        "message": msg,
        "expected_anchors": [
            "`] = await Promise.all([`",
            "`Promise.all([` (the import list)",
            "`additionalModuleRoutes: [`",
        ],
        "hint": "If the file shape changed, fall back to a manual Edit and update this tool's anchors.",
    }


def _matching_bracket(text: str, open_idx: int, opener: str, closer: str) -> int:
    if open_idx >= len(text) or text[open_idx] != opener:
        return -1
    depth = 0
    for i in range(open_idx, len(text)):
        c = text[i]
        if c == opener:
            depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return i
    return -1


def _matching_bracket_back(text: str, close_idx: int, opener: str, closer: str) -> int:
    if close_idx < 0 or close_idx >= len(text) or text[close_idx] != closer:
        return -1
    depth = 0
    for i in range(close_idx, -1, -1):
        c = text[i]
        if c == closer:
            depth += 1
        elif c == opener:
            depth -= 1
            if depth == 0:
                return i
    return -1
