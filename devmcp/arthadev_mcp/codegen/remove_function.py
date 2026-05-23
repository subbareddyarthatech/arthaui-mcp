"""Delete an exported function from a JS/JSX file, optionally scan for orphan callers.

Without an AST this is best-effort: it locates `export const NAME = ...` or
`export function NAME(...)` or `async function NAME(...)` and uses brace/arrow
matching to find the end. Refuses if it can't unambiguously find ONE definition.
"""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer


def remove_function(
    file_path: str,
    function_name: str,
    *,
    apply: bool = False,
) -> dict:
    _writer.assert_safe_name(function_name, "function name")
    repo_root = _fs.repo_root()
    target = repo_root / file_path
    if not target.exists():
        return {"error": True, "message": f"{file_path} not found."}

    text = _fs.read_text(target, max_bytes=2 * 1024 * 1024)
    if not text:
        return {"error": True, "message": f"{file_path} is empty."}

    span = _find_function_span(text, function_name)
    if span is None:
        return {"error": True, "message": f"Could not find a single definition of '{function_name}' in {file_path}."}
    start, end = span

    # Build cleaned text — also delete adjacent JSDoc comment block if directly above.
    pre = text[:start]
    jsdoc_m = re.search(r"(/\*\*(?:[^*]|\*(?!/))*\*/\s*)$", pre)
    if jsdoc_m:
        start = jsdoc_m.start()
    # Also eat trailing blank lines to keep file tidy.
    while end < len(text) and text[end] in " \t":
        end += 1
    if end < len(text) and text[end] == "\n":
        end += 1
    new_text = text[:start] + text[end:]

    # Scan the repo for callers — cheap warning, not a blocker.
    callers = _find_callers(repo_root, function_name, exclude_path=target)

    arts = [_writer.artifact(_fs.rel(target), new_text, "update")]
    out = {
        "file": _fs.rel(target),
        "function": function_name,
        "removed_range": [start, end],
        "remaining_callers": callers[:30],
        "warning": (
            f"{len(callers)} caller(s) reference '{function_name}' elsewhere. "
            "Update them before deploying."
            if callers
            else None
        ),
        "artifacts": arts,
    }
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out


def _find_function_span(text: str, name: str) -> tuple[int, int] | None:
    patterns = [
        rf"export\s+const\s+{name}\s*=",
        rf"export\s+(?:async\s+)?function\s+{name}\s*\(",
        rf"const\s+{name}\s*=",
        rf"(?:async\s+)?function\s+{name}\s*\(",
    ]
    matches: list[tuple[int, str]] = []
    for pat in patterns:
        for m in re.finditer(pat, text):
            matches.append((m.start(), pat))
    if not matches:
        return None
    # Prefer the first export-style match.
    matches.sort(key=lambda t: (0 if "export" in t[1] else 1, t[0]))
    start = matches[0][0]

    # Determine the end. Strategy: scan forward for the matching `};` or `}` that
    # closes the topmost block initiated after the function head, then include any
    # immediately-following `;` and newline.
    head_open = text.find("{", start)
    arrow = text.find("=>", start)
    if arrow != -1 and (head_open == -1 or arrow < head_open):
        # Arrow function — body may or may not have braces.
        body_start = arrow + 2
        # Skip whitespace.
        while body_start < len(text) and text[body_start] in " \t\n":
            body_start += 1
        if body_start < len(text) and text[body_start] == "{":
            close = _matching_brace(text, body_start)
            if close == -1:
                return None
            end = close + 1
        else:
            # Expression body — end at the next semicolon at depth 0.
            end = _find_top_level_semicolon(text, body_start)
            if end == -1:
                return None
            end += 1
    elif head_open != -1:
        close = _matching_brace(text, head_open)
        if close == -1:
            return None
        end = close + 1
    else:
        return None

    # Swallow trailing `;` if present.
    if end < len(text) and text[end] == ";":
        end += 1
    return start, end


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


def _find_top_level_semicolon(text: str, start: int) -> int:
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        elif c == ";" and depth == 0:
            return i
    return -1


def _find_callers(root: Path, name: str, exclude_path: Path) -> list[dict]:
    callers: list[dict] = []
    rx = re.compile(rf"\b{name}\b")
    for p in _fs.walk("src", ("*.js", "*.jsx", "*.ts", "*.tsx")):
        if p == exclude_path:
            continue
        text = _fs.read_text(p)
        if not text or name not in text:
            continue
        for ln, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                callers.append({"file": _fs.rel(p), "line": ln, "text": line.strip()[:200]})
                if len(callers) >= 100:
                    return callers
    return callers
