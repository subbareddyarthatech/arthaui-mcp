"""Extend an existing Redux slice — add a state field, or add an async thunk."""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer


def _find_reducer(repo_root: Path, module_camel: str) -> Path | None:
    module_dir = repo_root / "src" / "modules" / module_camel
    if not module_dir.exists():
        return None
    direct = module_dir / f"{module_camel}.reducer.js"
    if direct.exists():
        return direct
    for p in module_dir.iterdir():
        if p.is_file() and p.name.endswith(".reducer.js"):
            return p
    return None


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


def _miss(msg: str, *anchors: str) -> dict:
    return {"error": True, "message": msg, "expected_anchors": list(anchors)}


def add_redux_state_field(
    module: str,
    slice_key: str,
    *,
    default_value: str = "null",
    loading: bool = True,
    apply: bool = False,
) -> dict:
    """Append a field to initialState, using the `{loading, data}` shape if loading=True."""
    _writer.assert_safe_name(module, "module")
    _writer.assert_safe_name(slice_key, "slice key")
    module_camel = _writer.camel_case(module)
    repo_root = _fs.repo_root()
    target = _find_reducer(repo_root, module_camel)
    if not target:
        return _miss(f"No *.reducer.js in src/modules/{module_camel}.")

    text = _fs.read_text(target)
    if re.search(rf"\b{slice_key}\s*:\s*", text):
        return {"error": True, "message": f"slice_key '{slice_key}' already exists in initialState."}

    anchor = re.search(r"const\s+initialState\s*=\s*\{", text)
    if not anchor:
        return _miss("`const initialState = {` anchor not found.", "const initialState = {")
    open_brace = anchor.end() - 1
    close_brace = _matching_brace(text, open_brace)
    if close_brace == -1:
        return _miss("Unbalanced braces in initialState block.")

    field_value = (
        f"{{ loading: false, data: {default_value} }}"
        if loading
        else default_value
    )
    body = text[open_brace + 1:close_brace]
    sep = "" if body.rstrip().endswith(",") or not body.strip() else ","
    new_body = f"{body.rstrip()}{sep}\n  {slice_key}: {field_value},\n"
    new_text = text[:open_brace + 1] + new_body + text[close_brace:]

    arts = [_writer.artifact(_fs.rel(target), new_text, "update")]
    out = {"module": module_camel, "slice_key": slice_key, "artifacts": arts}
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out


def add_redux_async_thunk(
    module: str,
    thunk_name: str,
    service_function: str,
    *,
    slice_key: str | None = None,
    apply: bool = False,
) -> dict:
    """Add an RTK createAsyncThunk + extraReducers cases (pending/fulfilled/rejected).

    Reuses the project's `{loading, data, error}` pattern.
    """
    _writer.assert_safe_name(module, "module")
    _writer.assert_safe_name(thunk_name, "thunk name")
    _writer.assert_safe_name(service_function, "service function")
    module_camel = _writer.camel_case(module)
    key = slice_key or thunk_name.replace("fetch", "").replace("get", "").lower() or "data"

    repo_root = _fs.repo_root()
    target = _find_reducer(repo_root, module_camel)
    if not target:
        return _miss(f"No *.reducer.js in src/modules/{module_camel}.")

    text = _fs.read_text(target)
    if f"{thunk_name} =" in text or f" {thunk_name}(" in text:
        return {"error": True, "message": f"Thunk '{thunk_name}' already exists."}

    # 1. Add createAsyncThunk import alongside createSlice.
    if "createAsyncThunk" not in text:
        text = re.sub(
            r"import\s+\{([^}]*createSlice[^}]*)\}\s+from\s+['\"]@reduxjs/toolkit['\"]",
            lambda m: "import { " + (m.group(1).strip() + ", createAsyncThunk").strip(", ") + " } from '@reduxjs/toolkit'",
            text,
            count=1,
        )

    # 2. Add import for the service function if not already present.
    service_import_re = re.compile(rf"import\s+\{{[^}}]*\b{service_function}\b[^}}]*\}}", re.MULTILINE)
    if not service_import_re.search(text):
        # Insert a service import after the last existing import.
        imports = list(re.finditer(r"^import .+;\s*$", text, re.MULTILINE))
        if imports:
            ip = imports[-1].end()
            text = (
                text[:ip]
                + f"\nimport {{ {service_function} }} from './httpServices';"
                + text[ip:]
            )

    # 3. Ensure initialState has the slot.
    if not re.search(rf"\b{key}\s*:\s*", text):
        anchor = re.search(r"const\s+initialState\s*=\s*\{", text)
        if not anchor:
            return _miss("initialState block not found.")
        open_brace = anchor.end() - 1
        close_brace = _matching_brace(text, open_brace)
        if close_brace == -1:
            return _miss("Unbalanced initialState braces.")
        body = text[open_brace + 1:close_brace]
        sep = "" if body.rstrip().endswith(",") or not body.strip() else ","
        new_body = f"{body.rstrip()}{sep}\n  {key}: {{ loading: false, data: null, error: null }},\n"
        text = text[:open_brace + 1] + new_body + text[close_brace:]

    # 4. Add the createAsyncThunk definition just above the createSlice call.
    cs_anchor = re.search(r"const\s+\w+Slice\s*=\s*createSlice\(", text)
    if not cs_anchor:
        return _miss("createSlice declaration not found.")
    thunk_def = (
        f"\nexport const {thunk_name} = createAsyncThunk(\n"
        f"  '{module_camel}/{thunk_name}',\n"
        f"  async (arg, thunkAPI) => {{\n"
        f"    try {{\n"
        f"      return await {service_function}(arg);\n"
        f"    }} catch (error) {{\n"
        f"      return thunkAPI.rejectWithValue(error.message);\n"
        f"    }}\n"
        f"  }}\n"
        f");\n\n"
    )
    text = text[:cs_anchor.start()] + thunk_def + text[cs_anchor.start():]

    # 5. Add extraReducers — append to existing block or create one.
    er_anchor = re.search(r"extraReducers\s*:\s*\(\s*builder\s*\)\s*=>\s*\{", text)
    cases_snippet = (
        f"    builder.addCase({thunk_name}.pending, (state) => {{\n"
        f"      state.{key} = {{ loading: true, data: null, error: null }};\n"
        f"    }});\n"
        f"    builder.addCase({thunk_name}.fulfilled, (state, action) => {{\n"
        f"      state.{key} = {{ loading: false, data: action.payload, error: null }};\n"
        f"    }});\n"
        f"    builder.addCase({thunk_name}.rejected, (state, action) => {{\n"
        f"      state.{key} = {{ loading: false, data: null, error: action.payload }};\n"
        f"    }});\n"
    )
    if er_anchor:
        open_brace = er_anchor.end() - 1
        close_brace = _matching_brace(text, open_brace)
        if close_brace == -1:
            return _miss("Unbalanced extraReducers braces.")
        text = text[:close_brace] + "\n" + cases_snippet + "  " + text[close_brace:]
    else:
        # Insert an extraReducers block before the closing `}` of createSlice({...}).
        cs_open = text.find("{", cs_anchor.end() - 1)
        cs_close = _matching_brace(text, cs_open)
        if cs_close == -1:
            return _miss("Unbalanced createSlice braces.")
        new_block = (
            "\n  extraReducers: (builder) => {\n"
            + cases_snippet
            + "  },\n"
        )
        text = text[:cs_close] + new_block + text[cs_close:]

    arts = [_writer.artifact(_fs.rel(target), text, "update")]
    out = {
        "module": module_camel,
        "thunk_name": thunk_name,
        "service_function": service_function,
        "slice_key": key,
        "artifacts": arts,
    }
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out
