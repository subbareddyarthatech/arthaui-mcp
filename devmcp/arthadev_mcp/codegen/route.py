"""Add a route to an existing module's routesConfig + create a stub component."""

import re
from pathlib import Path

from ..repo import _fs
from . import _templates, _writer


def scaffold_route(
    module: str,
    path: str,
    component_name: str,
    *,
    component_kind: str = "page",
    apply: bool = False,
    force: bool = False,
) -> dict:
    _writer.assert_safe_name(module, "module name")
    _writer.assert_safe_name(component_name, "component name")
    component = _writer.pascal_case(component_name)
    module_camel = _writer.camel_case(module)

    repo_root = _fs.repo_root()
    module_dir = repo_root / "src" / "modules" / module_camel
    if not module_dir.exists():
        return {"error": True, "message": f"Module '{module_camel}' does not exist. Scaffold it first."}

    rc_path = None
    for candidate in ("routesConfig.jsx", "routesConfig.js"):
        if (module_dir / candidate).exists():
            rc_path = module_dir / candidate
            break
    if rc_path is None:
        return {"error": True, "message": f"No routesConfig.{{js,jsx}} found in {module_camel}."}

    original = _fs.read_text(rc_path)
    if not original:
        return {"error": True, "message": f"Could not read {rc_path}."}

    # Insert lazy import below existing imports.
    lazy_line = f'const {component} = lazy(() => import("./components/{component}"));'
    if lazy_line not in original:
        # Find the last existing `const … = lazy(...)` declaration and insert after it.
        m = list(re.finditer(r"^const\s+\w+\s*=\s*lazy\(.*?\);?\s*$", original, re.MULTILINE))
        if m:
            insert_at = m[-1].end()
            updated = original[:insert_at] + "\n" + lazy_line + original[insert_at:]
        else:
            # Insert after imports block.
            imports_end = max(
                (mo.end() for mo in re.finditer(r"^import .*?;?\s*$", original, re.MULTILINE)),
                default=0,
            )
            updated = original[:imports_end] + "\n\n" + lazy_line + original[imports_end:]
    else:
        updated = original

    # Insert the new route entry into the FIRST `children: [` block.
    new_entry = (
        f"      {{\n"
        f"        path: \"{path}\",\n"
        f"        element: withSuspense({component}),\n"
        f"      }},\n"
    )
    children_match = re.search(r"children\s*:\s*\[", updated)
    if not children_match:
        return {
            "error": True,
            "message": f"routesConfig in {module_camel} has no `children: [` block to extend.",
        }
    # Find matching closing bracket, naive: assume the next `\n    ],` after children:[
    insert_after = children_match.end()
    closing = re.search(r"\n\s*\],?\s*\n", updated[insert_after:])
    if not closing:
        return {"error": True, "message": "Could not locate the closing ']' of the children array."}
    abs_close = insert_after + closing.start() + 1  # position of newline before ']'
    updated = updated[:abs_close] + new_entry + updated[abs_close:]

    # Component stub artifact.
    if component_kind == "card":
        comp_body = _templates.COMPONENT_CARD_TEMPLATE.format(Component=component, props_destructure="")
    elif component_kind == "form":
        comp_body = _templates.COMPONENT_FORM_TEMPLATE.format(Component=component, props_destructure="")
    else:
        comp_body = _templates.COMPONENT_PAGE_TEMPLATE.format(Component=component, props_destructure="")
    comp_rel = f"src/modules/{module_camel}/components/{component}.jsx"

    arts = [
        _writer.artifact(_fs.rel(rc_path), updated, "update"),
        _writer.artifact(comp_rel, comp_body, "create"),
    ]
    out = {
        "module": module_camel,
        "path": path,
        "component": component,
        "artifacts": arts,
    }
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=force)
    else:
        out["applied"] = False
    return out
