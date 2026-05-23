"""Filesystem helpers — walk + grep with sensible ignores. No external deps."""

import os
import re
from pathlib import Path
from typing import Iterable

from ..config import settings

IGNORED_DIRS = {
    "node_modules", ".git", "dist", "build", ".next", "coverage", ".vite",
    ".turbo", ".cache", "out", ".vscode", ".idea",
}

MAX_FILE_BYTES = 256 * 1024  # default cap; pass larger explicitly when needed


def repo_root() -> Path:
    root = Path(settings.local_repo_path or os.getcwd())
    return root


def assert_repo() -> Path:
    root = repo_root()
    if not root.exists():
        raise FileNotFoundError(f"LOCAL_REPO_PATH not found: {root}")
    if not (root / "package.json").exists() and not (root / ".git").exists():
        # Not strictly a JS repo but tolerate (only emit a warning via the caller).
        pass
    return root


def walk(subpath: str = "", patterns: Iterable[str] | None = None) -> list[Path]:
    """Yield files under repo/subpath, optionally filtered by glob patterns (e.g. '*.jsx')."""
    root = assert_repo() / subpath
    if not root.exists():
        return []
    matches: list[Path] = []
    patterns_l = list(patterns or [])
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
        for name in filenames:
            if patterns_l and not any(_match_glob(name, p) for p in patterns_l):
                continue
            matches.append(Path(dirpath) / name)
    return matches


def _match_glob(name: str, pattern: str) -> bool:
    # Tiny glob: '*' matches anything in the filename, suffix match for '*.ext'.
    if pattern.startswith("*."):
        return name.endswith(pattern[1:])
    if pattern.endswith(".*"):
        return name.startswith(pattern[:-2])
    return name == pattern


def read_text(path: Path, max_bytes: int = MAX_FILE_BYTES) -> str:
    try:
        data = path.read_bytes()[:max_bytes]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


def grep(
    pattern: str,
    subpath: str = "src",
    file_patterns: Iterable[str] = ("*.js", "*.jsx", "*.ts", "*.tsx"),
    max_matches: int = 200,
) -> list[dict]:
    """Return up to max_matches `{file, line, text}` records of regex matches under subpath."""
    rx = re.compile(pattern)
    root = assert_repo()
    out: list[dict] = []
    for path in walk(subpath, file_patterns):
        text = read_text(path)
        if not text:
            continue
        for i, line in enumerate(text.splitlines(), start=1):
            if rx.search(line):
                rel = path.relative_to(root).as_posix()
                out.append({"file": rel, "line": i, "text": line.strip()[:300]})
                if len(out) >= max_matches:
                    return out
    return out


def rel(path: Path) -> str:
    try:
        return path.relative_to(repo_root()).as_posix()
    except ValueError:
        return str(path)
