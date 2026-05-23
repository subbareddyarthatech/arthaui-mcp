"""Find where the codebase calls a particular API endpoint."""

import re

from . import _fs

CLIENT_NAMES = (
    "coreApiClientMethods",
    "exchangeApiClientMethods",
    "banksApiClientMethods",
    "cardsApiClientMethods",
    "paymentsApiClientMethods",
    "loyaltyApiClientMethods",
    "cardClientMethods",
    "appClientMethods",
)


def find_api_calls(endpoint_substring: str, limit: int = 50) -> dict:
    """Locate every call into a Neo Bank microservice whose URL contains `endpoint_substring`.

    Greps the project for known apisauce client method calls. Returns file + line + the
    full call expression (shortened).
    """
    q = (endpoint_substring or "").strip()
    if not q:
        return {"error": True, "message": "endpoint_substring is required."}

    method_re = re.compile(
        r"(?:" + "|".join(CLIENT_NAMES) + r")\.(get|post|put|delete)\("
    )
    sub_re = re.compile(re.escape(q), re.IGNORECASE)
    files = _fs.walk("src", ("*.js", "*.jsx", "*.ts", "*.tsx"))

    matches: list[dict] = []
    for p in files:
        text = _fs.read_text(p)
        if not text or not sub_re.search(text):
            continue
        for ln, line in enumerate(text.splitlines(), 1):
            if not method_re.search(line):
                continue
            if not sub_re.search(line):
                continue
            matches.append(
                {
                    "file": _fs.rel(p),
                    "line": ln,
                    "method": method_re.search(line).group(1).upper(),
                    "expression": line.strip()[:300],
                }
            )
            if len(matches) >= limit:
                return {"count": len(matches), "calls": matches}
    return {"count": len(matches), "calls": matches}


def list_api_clients() -> dict:
    """Return the apisauce client identifiers defined under src/api/."""
    out: list[dict] = []
    for hit in _fs.grep(
        r"(?:const|let|var)\s+([a-zA-Z0-9_]+ApiClientMethods)\s*=",
        subpath="src/api",
        file_patterns=("*.js", "*.jsx"),
    ):
        m = re.search(r"const\s+([a-zA-Z0-9_]+)", hit["text"])
        if m:
            out.append({"client": m.group(1), "declared_in": hit["file"], "line": hit["line"]})
    return {"count": len(out), "clients": out}
