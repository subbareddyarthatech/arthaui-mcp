"""Add translation keys to public/locales/<locale>/translation.json files."""

import json
from pathlib import Path

from ..repo import _fs
from . import _writer


def add_translation_keys(
    keys: dict[str, str],
    *,
    locales: list[str] | None = None,
    apply: bool = False,
) -> dict:
    """Insert keys (dot-paths) into translation.json files.

    `keys` looks like {"profile.title": "My Profile", "common.save": "Save"}.
    By default the English value is inserted into every locale (translators fix non-English later).
    """
    if not keys:
        return {"error": True, "message": "`keys` must be a non-empty dict of {dot.path: text}."}

    repo_root = _fs.repo_root()
    locales_dir = repo_root / "public" / "locales"
    if not locales_dir.exists():
        return {"error": True, "message": f"No {locales_dir} directory."}

    available = sorted(d.name for d in locales_dir.iterdir() if d.is_dir())
    targets = locales or available
    invalid = [l for l in targets if l not in available]
    if invalid:
        return {"error": True, "message": f"Unknown locales: {invalid}. Available: {available}"}

    arts: list[dict] = []
    for locale in targets:
        f = locales_dir / locale / "translation.json"
        if not f.exists():
            continue
        data = json.loads(_fs.read_text(f, max_bytes=4 * 1024 * 1024))
        for dot_path, val in keys.items():
            _set_nested(data, dot_path.split("."), val)
        new_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        arts.append(_writer.artifact(_fs.rel(f), new_text, "update"))

    out = {"locales_updated": [a["path"] for a in arts], "keys_added": list(keys.keys()), "artifacts": arts}
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out


def _set_nested(obj: dict, path_parts: list[str], value: str) -> None:
    cur = obj
    for part in path_parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[path_parts[-1]] = value
