"""Local git queries — shells out to `git` against the configured repo path."""

import asyncio
import os
from pathlib import Path

from ..config import settings


def _cwd() -> str:
    return settings.local_repo_path or os.getcwd()


async def _git(*args: str) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        "git", *args,
        cwd=_cwd(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return (
        proc.returncode or 0,
        stdout.decode("utf-8", errors="replace").strip(),
        stderr.decode("utf-8", errors="replace").strip(),
    )


async def current_branch() -> dict:
    """Branch name, HEAD SHA, ahead/behind upstream, dirty file count."""
    if not (Path(_cwd()) / ".git").exists():
        return {"error": True, "message": f"'{_cwd()}' is not a git repo. Set LOCAL_REPO_PATH."}

    rc, branch, _ = await _git("branch", "--show-current")
    if rc != 0:
        return {"error": True, "message": "git branch failed"}
    _, sha, _ = await _git("rev-parse", "HEAD")
    _, status_porcelain, _ = await _git("status", "--porcelain")
    dirty_count = len([line for line in status_porcelain.splitlines() if line.strip()])

    ahead = behind = 0
    upstream = None
    rc, ahead_behind, _ = await _git("rev-list", "--left-right", "--count", "@{u}...HEAD")
    if rc == 0 and ahead_behind:
        parts = ahead_behind.split()
        if len(parts) == 2:
            behind = int(parts[0])
            ahead = int(parts[1])
        _, upstream, _ = await _git("rev-parse", "--abbrev-ref", "@{u}")

    return {
        "branch": branch,
        "head_sha": sha[:12] if sha else None,
        "upstream": upstream or None,
        "commits_ahead": ahead,
        "commits_behind": behind,
        "dirty_files": dirty_count,
        "repo_path": _cwd(),
    }


async def recent_commits(n: int = 10) -> dict:
    """`git log` on the current branch, formatted."""
    if not (Path(_cwd()) / ".git").exists():
        return {"error": True, "message": f"'{_cwd()}' is not a git repo."}
    rc, out, err = await _git(
        "log", f"-n{n}", "--pretty=format:%h%x1f%an%x1f%ae%x1f%ad%x1f%s", "--date=iso"
    )
    if rc != 0:
        return {"error": True, "message": err or "git log failed"}
    commits = []
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\x1f")
        if len(parts) != 5:
            continue
        sha, author, email, date, subject = parts
        commits.append(
            {"sha": sha, "author": author, "email": email, "date": date, "subject": subject}
        )
    return {"count": len(commits), "commits": commits}
