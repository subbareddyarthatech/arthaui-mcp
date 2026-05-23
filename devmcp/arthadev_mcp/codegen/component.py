"""Scaffold a single component file in a module's components/ dir (or a chosen path)."""

from pathlib import Path

from ..repo import _fs
from . import _templates, _writer


def scaffold_component(
    module: str,
    name: str,
    *,
    kind: str = "page",  # page | card | form
    subdir: str = "components",
    props: list[str] | None = None,
    apply: bool = False,
    force: bool = False,
) -> dict:
    _writer.assert_safe_name(module, "module name")
    _writer.assert_safe_name(name, "component name")
    pascal = _writer.pascal_case(name)
    module_camel = _writer.camel_case(module)

    props_destructure = ""
    if props:
        joined = ", ".join(p for p in props if p)
        props_destructure = f"{{ {joined} }}"

    if kind == "card":
        body = _templates.COMPONENT_CARD_TEMPLATE.format(
            Component=pascal, props_destructure=props_destructure
        )
    elif kind == "form":
        body = _templates.COMPONENT_FORM_TEMPLATE.format(
            Component=pascal, props_destructure=props_destructure
        )
    elif kind == "page":
        body = _templates.COMPONENT_PAGE_TEMPLATE.format(
            Component=pascal, props_destructure=props_destructure
        )
    else:
        return {"error": True, "message": f"Unknown kind '{kind}'. Use page | card | form."}

    rel_path = f"src/modules/{module_camel}/{subdir}/{pascal}.jsx" if subdir else f"src/modules/{module_camel}/{pascal}.jsx"

    arts = [_writer.artifact(rel_path, body, "create")]
    out = {"component": pascal, "module": module_camel, "kind": kind, "artifacts": arts}
    if apply:
        out["applied"] = _writer.apply(Path(_fs.repo_root()), arts, force=force)
    else:
        out["applied"] = False
    return out
