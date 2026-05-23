"""Scaffold a new feature module under src/modules/<name>/."""

from pathlib import Path

from ..repo import _fs
from . import _templates, _writer


def scaffold_module(
    name: str,
    *,
    with_reducer: bool = True,
    apply: bool = False,
    force: bool = False,
) -> dict:
    """Build artifacts for a fresh feature module skeleton."""
    _writer.assert_safe_name(name, "module name")
    module_camel = _writer.camel_case(name)
    module_pascal = _writer.pascal_case(name)
    module_kebab = _writer.kebab_case(name)

    repo_root = _fs.repo_root()
    base = f"src/modules/{module_camel}"

    existing = repo_root / base
    if existing.exists() and not force:
        return {
            "error": True,
            "message": f"Module already exists at {base}. Pass force=true to overwrite.",
        }

    arts: list[dict] = []
    arts.append(_writer.artifact(
        f"{base}/routesConfig.jsx",
        _templates.ROUTES_CONFIG_TEMPLATE.format(Module=module_pascal, path=module_kebab),
        "create",
    ))
    arts.append(_writer.artifact(
        f"{base}/index.jsx",
        _templates.MODULE_INDEX_TEMPLATE.format(Module=module_pascal, path=module_kebab),
        "create",
    ))
    arts.append(_writer.artifact(
        f"{base}/Layout.jsx",
        _templates.MODULE_LAYOUT_TEMPLATE.format(Module=module_pascal, path=module_kebab),
        "create",
    ))
    arts.append(_writer.artifact(
        f"{base}/httpServices.js",
        _templates.HTTP_SERVICE_TEMPLATE.format(
            module=module_camel,
            Module=module_pascal,
            client="coreApiClientMethods",
            example_path=f"{module_kebab}/example",
        ),
        "create",
    ))
    if with_reducer:
        arts.append(_writer.artifact(
            f"{base}/{module_camel}.reducer.js",
            _templates.REDUCER_TEMPLATE.format(camel=module_camel),
            "create",
        ))
    arts.append(_writer.artifact(
        f"{base}/components/.gitkeep",
        "",
        "create",
    ))

    out = {"module": module_camel, "module_pascal": module_pascal, "artifacts": arts}
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=force)
    else:
        out["applied"] = False
        out["next_step"] = (
            "Review artifacts. Re-call with apply=true to write. After writing, register the "
            "module's RoutesConfig in src/core/layout/appRoutes.jsx (the scaffold doesn't touch "
            "that file)."
        )
    return out
