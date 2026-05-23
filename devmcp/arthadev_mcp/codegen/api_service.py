"""Append a new function to a module's httpServices.js, picking the right apisauce client."""

from pathlib import Path

from ..repo import _fs
from . import _templates, _writer


VALID_METHODS = {"get", "post", "put", "delete"}


def scaffold_api_service(
    module: str,
    function_name: str,
    method: str,
    url: str,
    *,
    apply: bool = False,
) -> dict:
    _writer.assert_safe_name(module, "module name")
    _writer.assert_safe_name(function_name, "function name")
    method_l = method.strip().lower()
    if method_l not in VALID_METHODS:
        return {"error": True, "message": f"method must be one of {sorted(VALID_METHODS)}"}

    module_camel = _writer.camel_case(module)
    repo_root = _fs.repo_root()
    module_dir = repo_root / "src" / "modules" / module_camel
    if not module_dir.exists():
        return {"error": True, "message": f"Module '{module_camel}' does not exist. Scaffold it first."}

    svc_path = None
    for candidate in ("httpServices.js", "httpService.js"):
        if (module_dir / candidate).exists():
            svc_path = module_dir / candidate
            break

    desired_client = _templates.http_service_client_for_url(url)

    if svc_path is None:
        # Create a fresh httpServices.js with the chosen client.
        new_content = (
            f"import {{ {desired_client} as appClientMethods }} from \"../../api/httpClient\";\n\n"
            + _function_block(function_name, method_l, url)
        )
        rel = f"src/modules/{module_camel}/httpServices.js"
        arts = [_writer.artifact(rel, new_content, "create")]
        out = {"function": function_name, "method": method_l.upper(), "client": desired_client, "artifacts": arts}
        if apply:
            out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
        else:
            out["applied"] = False
        return out

    original = _fs.read_text(svc_path)
    if desired_client not in original:
        # Add an import alongside the existing one (don't clobber).
        original = (
            f"import {{ {desired_client} as appClientMethods }} from \"../../api/httpClient\";\n"
            + original
        )

    if f"export const {function_name}" in original or f"function {function_name}" in original:
        return {
            "error": True,
            "message": f"Function '{function_name}' already exists in {svc_path.name}.",
        }

    updated = original.rstrip() + "\n\n" + _function_block(function_name, method_l, url)
    arts = [_writer.artifact(_fs.rel(svc_path), updated, "update")]
    out = {"function": function_name, "method": method_l.upper(), "client": desired_client, "artifacts": arts}
    if apply:
        out["applied"] = _writer.apply(Path(repo_root), arts, force=False)
    else:
        out["applied"] = False
    return out


def _function_block(name: str, method: str, url: str) -> str:
    if method == "get":
        body = f"    return await appClientMethods.get(`{url}`);"
    elif method == "delete":
        body = f"    return await appClientMethods.delete(`{url}`);"
    else:
        body = f"    return await appClientMethods.{method}(`{url}`, payload);"
    args = "" if method in ("get", "delete") else "payload"
    return (
        f"export const {name} = async ({args}) => {{\n"
        f"  try {{\n"
        f"{body}\n"
        f"  }} catch (error) {{\n"
        f"    throw error;\n"
        f"  }}\n"
        f"}};\n"
    )
