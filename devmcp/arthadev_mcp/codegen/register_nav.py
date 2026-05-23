"""Add a MobileNavItem entry to src/core/layout/header.jsx.

Scope note: the User repo's *desktop* sidebar is tenant-themed and its source isn't a
single editable file (multiple JSON/component layers per theme). This tool only handles
the well-defined MobileNavItem block. Desktop nav is left for a future tool once we
agree on a discovery convention.
"""

import re
from pathlib import Path

from ..repo import _fs
from . import _writer

HEADER_REL = "src/core/layout/header.jsx"


def add_navigation_entry(
    path: str,
    label: str,
    icon_class: str,
    *,
    apply: bool = False,
) -> dict:
    if not path or not label or not icon_class:
        return {"error": True, "message": "path, label, and icon_class are required."}

    repo_root = _fs.repo_root()
    target = repo_root / HEADER_REL
    if not target.exists():
        return _miss(f"{HEADER_REL} not found.")
    text = _fs.read_text(target)
    if not text:
        return _miss(f"Could not read {HEADER_REL}.")

    # Anchor: the closing `</div>` of the `custom-bottom-mobile-menu` block.
    container_m = re.search(r"className=\"flex justify-around items-center custom-bottom-mobile-menu\">", text)
    if not container_m:
        return _miss("Couldn't find the `custom-bottom-mobile-menu` container div.")

    # Find the matching `</div>` for this container by scanning from container_m.end().
    pos = container_m.end()
    depth = 1
    while pos < len(text):
        next_open = text.find("<div", pos)
        next_close = text.find("</div>", pos)
        if next_close == -1:
            return _miss("Unbalanced div tags after custom-bottom-mobile-menu.")
        if next_open != -1 and next_open < next_close:
            depth += 1
            pos = next_open + 4
            continue
        depth -= 1
        if depth == 0:
            container_close = next_close
            break
        pos = next_close + 6
    else:
        return _miss("Reached EOF while looking for the container's closing </div>.")

    new_line = (
        f'\n            <MobileNavItem to="{path}" iconClass="{icon_class}" label="{label}" />\n          '
    )
    if f'to="{path}"' in text:
        return {
            "error": True,
            "message": f"A MobileNavItem with path '{path}' already exists.",
        }
    new_text = text[:container_close] + new_line + text[container_close:]

    arts = [_writer.artifact(HEADER_REL, new_text, "update")]
    out = {
        "path": path,
        "label": label,
        "icon_class": icon_class,
        "scope": "mobile nav only (desktop sidebar not handled by this tool)",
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
            "`className=\"flex justify-around items-center custom-bottom-mobile-menu\">`",
        ],
    }
