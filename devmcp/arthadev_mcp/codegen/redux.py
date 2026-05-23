"""Add a synchronous reducer action to a module's <module>.reducer.js slice."""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer


def _matching_brace(text: str, open_idx: int) -> int:
    """Given the index of an opening `{`, return the index of its matching `}` (or -1)."""
    if open_idx >= len(text) or text[open_idx] != "{":
        return -1
    depth = 0
    i = open_idx
    while i < len(text):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def scaffold_redux_action(
    module: str,
    action_name: str,
    slice_key: str,
    *,
    apply: bool = False,
) -> dict:
    _writer.assert_safe_name(module, "module name")
    _writer.assert_safe_name(action_name, "action name")
    _writer.assert_safe_name(slice_key, "slice key")

    module_camel = _writer.camel_case(module)
    repo_root = _fs.repo_root()
    module_dir = repo_root / "src" / "modules" / module_camel
    if not module_dir.exists():
        return {"error": True, "message": f"Module '{module_camel}' does not exist."}

    # Find the reducer file: prefer <camel>.reducer.js; fall back to any *.reducer.js.
    candidates = sorted(p for p in module_dir.iterdir() if p.is_file() and p.name.endswith(".reducer.js"))
    if not candidates:
        return {"error": True, "message": f"No *.reducer.js found in {module_camel}. Scaffold the module with with_reducer=true."}
    target = next((p for p in candidates if p.name == f"{module_camel}.reducer.js"), candidates[0])

    original = _fs.read_text(target)
    if not original:
        return {"error": True, "message": f"Could not read {target}."}

    if f"{action_name}(" in original or f"{action_name}:" in original:
        return {"error": True, "message": f"Action '{action_name}' already exists."}

    # Ensure initialState has the slice_key. If missing, add it before the OUTER closing brace.
    if re.search(rf"\b{slice_key}\s*:\s*", original) is None:
        anchor = re.search(r"const\s+initialState\s*=\s*\{", original)
        if not anchor:
            return {"error": True, "message": "Could not find initialState block in reducer."}
        body_start = anchor.end()
        body_close = _matching_brace(original, body_start - 1)
        if body_close == -1:
            return {"error": True, "message": "Unbalanced braces in initialState block."}
        block = original[body_start:body_close]
        sep = "" if block.rstrip().endswith(",") or not block.strip() else ","
        new_block = f"{block.rstrip()}{sep}\n  {slice_key}: {{ loading: false, data: null }},\n"
        original = original[:body_start] + new_block + original[body_close:]

    # Add the reducer function in the reducers: { ... } block.
    reducer_fn = (
        f"    {action_name}(state, action) {{\n"
        f"      state.{slice_key} = {{ data: action.payload.data, loading: action.payload.loading }};\n"
        f"    }},\n"
    )
    rm = re.search(r"reducers\s*:\s*\{", original)
    if not rm:
        return {"error": True, "message": "Could not find reducers block in slice."}
    insert_at = rm.end()
    # Insert just after the opening brace.
    updated = original[:insert_at] + "\n" + reducer_fn + original[insert_at:]

    # Add to the named export destructure.
    export_match = re.search(r"export\s+const\s+\{([^}]*)\}\s*=\s*\w+Slice\.actions;", updated)
    if export_match:
        existing = export_match.group(1).strip().rstrip(",")
        sep = ", " if existing else ""
        new_exports = f"{existing}{sep}{action_name}"
        start, end = export_match.span(1)
        updated = updated[:start] + " " + new_exports + " " + updated[end:]
    else:
        # Append a new export line.
        updated = updated.rstrip() + f"\nexport const {{ {action_name} }} = {module_camel}Slice.actions;\n"

    arts = [_writer.artifact(_fs.rel(target), updated, "update")]
    out = {"module": module_camel, "action": action_name, "slice_key": slice_key, "artifacts": arts}
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out
