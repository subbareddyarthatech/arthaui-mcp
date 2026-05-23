"""Patch src/store/index.js to register a module's reducer with combineReducers."""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer

STORE_REL = "src/store/index.js"


def register_reducer_in_store(
    module: str,
    *,
    store_key: str | None = None,
    apply: bool = False,
) -> dict:
    _writer.assert_safe_name(module, "module name")
    module_camel = _writer.camel_case(module)
    reducer_var = f"{module_camel}Reducer"
    key = store_key or module_camel

    repo_root = _fs.repo_root()
    target = repo_root / STORE_REL
    if not target.exists():
        return _miss(f"{STORE_REL} not found.")
    text = _fs.read_text(target)
    if not text:
        return _miss(f"Could not read {STORE_REL}.")

    if reducer_var in text:
        return {
            "error": True,
            "message": f"{reducer_var} already imported in {STORE_REL} — looks already registered.",
        }

    # Confirm the module actually has a reducer file.
    module_dir = repo_root / "src" / "modules" / module_camel
    candidates = list(module_dir.glob("*.reducer.js")) if module_dir.exists() else []
    if not candidates:
        return _miss(
            f"No *.reducer.js in src/modules/{module_camel}. "
            "Scaffold one first (scaffold_module with_reducer=true)."
        )
    rel_reducer = candidates[0].relative_to(repo_root).as_posix().removeprefix("src/")
    # The store imports use paths relative to src/store/, so prepend ../.
    import_path = f"../{rel_reducer}".removesuffix(".js")

    # ── Anchor 1: last existing `import ... from '...';` line.
    imports = list(re.finditer(r"^import .+;\s*$", text, re.MULTILINE))
    if not imports:
        return _miss("No `import` lines found in store/index.js.")
    last_import_end = imports[-1].end()
    new_import_line = f"\nimport {reducer_var} from '{import_path}';"
    new_text = text[:last_import_end] + new_import_line + text[last_import_end:]

    # ── Anchor 2: combineReducers({...}).
    cr_match = re.search(r"combineReducers\s*\(\s*\{", new_text)
    if not cr_match:
        return _miss("Couldn't find `combineReducers({` anchor.")
    body_open = cr_match.end() - 1  # at the `{`
    body_close = _matching_brace(new_text, body_open)
    if body_close == -1:
        return _miss("Couldn't locate the closing `}` of combineReducers.")
    new_entry = f"  {key}: {reducer_var},\n"
    new_text = new_text[:body_close] + new_entry + new_text[body_close:]

    arts = [_writer.artifact(STORE_REL, new_text, "update")]
    out = {
        "module": module_camel,
        "reducer_var": reducer_var,
        "store_key": key,
        "import_path": import_path,
        "artifacts": arts,
    }
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out


def _miss(msg: str) -> dict:
    return {
        "error": True,
        "message": msg,
        "expected_anchors": [
            "`import` lines (the last one)",
            "`combineReducers({` (and its matching `})`)",
        ],
    }


def _matching_brace(text: str, open_idx: int) -> int:
    if open_idx >= len(text) or text[open_idx] != "{":
        return -1
    depth = 0
    for i in range(open_idx, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1
