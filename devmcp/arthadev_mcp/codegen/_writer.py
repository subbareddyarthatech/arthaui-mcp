"""Artifact dataclass + safe writer.

Every codegen tool returns a list of Artifact dicts. By default tools are dry-run
(no FS writes); the dispatcher only calls `apply()` when the caller passes apply=True.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

ALLOWED_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def assert_safe_name(name: str, label: str = "name") -> None:
    if not ALLOWED_NAME.match(name):
        raise ValueError(
            f"Invalid {label} '{name}'. Use a JavaScript identifier (letters, digits, underscore; start with letter)."
        )


def pascal_case(name: str) -> str:
    parts = re.split(r"[_\-\s]", name)
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


def camel_case(name: str) -> str:
    pc = pascal_case(name)
    return pc[:1].lower() + pc[1:]


def kebab_case(name: str) -> str:
    s = re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()
    return re.sub(r"[_\s]+", "-", s)


Action = Literal["create", "update"]


def artifact(path: str, content: str, action: Action) -> dict:
    return {"path": path, "action": action, "content": content}


def apply(repo_root: Path, artifacts: list[dict], force: bool = False) -> list[str]:
    """Write artifacts to disk. Returns a list of friendly status messages.

    Refused in hosted mode — the server has no access to the dev's filesystem, so any
    write here would land on the server's checked-out copy and be useless to the caller.
    Hosted callers receive the `artifacts` field and apply them via Claude's built-in
    Write/Edit tools on the local machine.
    """
    from ..config import settings
    if settings.hosted_mode:
        raise RuntimeError(
            "Hosted mode: server cannot write to your filesystem. Use the returned "
            "`artifacts` and apply each one with the built-in Write/Edit tool on your "
            "local clone of the repo."
        )

    messages: list[str] = []
    for a in artifacts:
        p = repo_root / a["path"]
        p.parent.mkdir(parents=True, exist_ok=True)
        if a["action"] == "create":
            if p.exists() and not force:
                messages.append(f"SKIP  {a['path']} (already exists; pass force=true to overwrite)")
                continue
            p.write_text(a["content"], encoding="utf-8", newline="\n")
            messages.append(f"CREATE {a['path']}")
        elif a["action"] == "update":
            p.write_text(a["content"], encoding="utf-8", newline="\n")
            messages.append(f"UPDATE {a['path']}")
        else:
            messages.append(f"SKIP  {a['path']} (unknown action {a['action']})")
    return messages
