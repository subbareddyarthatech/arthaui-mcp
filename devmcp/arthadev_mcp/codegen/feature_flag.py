"""Wrap a JSX element with a feature-flag conditional.

Transforms:
    <SomeBlock ... />
into:
    {flags.useNewWalletList && <SomeBlock ... />}

`flag_expression` is the JS expression to evaluate (e.g. `flags.useNewWalletList`
or `window.runtimeConfig.VITE_APP_X === "true"`). Caller picks the convention.
"""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer


def add_feature_flag_gate(
    file_path: str,
    element_anchor: str,
    flag_expression: str,
    *,
    apply: bool = False,
) -> dict:
    """`element_anchor` is a substring of the opening tag to find, e.g. '<SomeBlock' or 'data-testid="payouts"'.

    The first match wins. Fails if anchor matches >1 location (ambiguity refused).
    """
    if not (file_path and element_anchor and flag_expression):
        return {"error": True, "message": "file_path, element_anchor, and flag_expression are required."}
    repo_root = _fs.repo_root()
    target = repo_root / file_path
    if not target.exists():
        return {"error": True, "message": f"{file_path} not found."}
    text = _fs.read_text(target, max_bytes=2 * 1024 * 1024)
    if not text:
        return {"error": True, "message": f"{file_path} is empty."}

    anchor_positions = [
        i for i in range(len(text)) if text.startswith(element_anchor, i) and i > 0 and text[i - 1] != "/"
    ]
    if not anchor_positions:
        return {"error": True, "message": f"Anchor '{element_anchor}' not found in {file_path}."}
    if len(anchor_positions) > 1:
        return {
            "error": True,
            "message": f"Anchor '{element_anchor}' is ambiguous: matches {len(anchor_positions)} places. Make it more specific.",
        }
    anchor_idx = anchor_positions[0]

    # Find the START of the opening tag (`<`) at or before anchor_idx.
    tag_start = text.rfind("<", 0, anchor_idx + 1)
    if tag_start == -1:
        return {"error": True, "message": "Could not locate opening `<` for the element."}

    # Find the end of the element — either self-closing `/>` or matching `</Tag>`.
    end_idx = _find_element_end(text, tag_start)
    if end_idx == -1:
        return {"error": True, "message": "Could not locate the element's end (no matching `/>` or `</Tag>`)."}

    element_text = text[tag_start:end_idx + 1]
    if flag_expression in text[max(0, tag_start - 200):tag_start]:
        return {"error": True, "message": "Element seems already gated by this flag."}
    wrapped = f"{{{flag_expression} && ({element_text})}}"
    new_text = text[:tag_start] + wrapped + text[end_idx + 1:]

    arts = [_writer.artifact(_fs.rel(target), new_text, "update")]
    out = {
        "file": _fs.rel(target),
        "anchor": element_anchor,
        "flag_expression": flag_expression,
        "artifacts": arts,
    }
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out


def _find_element_end(text: str, tag_start: int) -> int:
    """Return the index of the LAST char of the JSX element starting at `tag_start`."""
    # Parse the opening tag.
    tag_name_m = re.match(r"<([A-Za-z][\w.]*)", text[tag_start:])
    if not tag_name_m:
        return -1
    tag_name = tag_name_m.group(1)

    # Walk forward, balancing < ... > and counting open/close tags.
    i = tag_start
    depth = 0
    while i < len(text):
        c = text[i]
        if c == "<":
            # Look at what follows.
            if text[i:i + 2] == "</":
                close_m = re.match(rf"</{re.escape(tag_name)}\s*>", text[i:])
                if close_m and depth == 1:
                    return i + close_m.end() - 1
                if close_m:
                    depth -= 1
                    i += close_m.end()
                    continue
            # Opening tag (or self-closing).
            tag_m = re.match(r"<([A-Za-z][\w.]*)([^>]*?)(/?)>", text[i:], re.DOTALL)
            if not tag_m:
                i += 1
                continue
            opens_name = tag_m.group(1)
            self_close = tag_m.group(3) == "/"
            end = i + tag_m.end() - 1
            if i == tag_start:
                if self_close:
                    return end
                depth = 1
                i = end + 1
                continue
            if opens_name == tag_name and not self_close:
                depth += 1
            i = end + 1
            continue
        i += 1
    return -1
